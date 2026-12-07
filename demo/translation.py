"""Translation application client over the local OpenAI-compatible HTTP API."""
from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit

DEFAULT_API_BASE = "http://127.0.0.1:7863"

DEMO_GENERATION = {
    "do_sample": True,
    "temperature": 0.7,
    "top_p": 0.6,
    "top_k": 20,
    "repetition_penalty": 1.05,
}

LANGUAGES = {
    "zh": "Chinese",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "ar": "Arabic",
    "th": "Thai",
}

LANGUAGES_ZH = {
    "zh": "中文",
    "en": "英语",
    "ja": "日语",
    "ko": "韩语",
    "fr": "法语",
    "de": "德语",
    "es": "西班牙语",
    "ar": "阿拉伯语",
    "th": "泰语",
}

_INPUT_ERROR_CODES = {
    "context_length_exceeded",
    "invalid_request_error",
    "unsupported_parameter",
    "unsupported_content",
    "payload_too_large",
    "queue_full",
}


class TranslationError(RuntimeError):
    def __init__(self, code: int, message: str, *, api_code: str | None = None):
        super().__init__(message)
        self.code = code
        self.api_code = api_code


def _normalize_api_base(api_base: str) -> tuple[str, str, int, str, str]:
    raw = (api_base or "").strip()
    if not raw:
        raise ValueError("API base URL must not be empty")
    parsed = urlsplit(raw)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValueError(f"Unsupported API base URL scheme: {api_base!r}")
    if not parsed.hostname:
        raise ValueError(f"API base URL must include a host: {api_base!r}")
    port = parsed.port or (443 if scheme == "https" else 80)
    prefix = parsed.path.rstrip("/")
    if prefix.endswith("/v1"):
        prefix = prefix[:-3]
    canonical = f"{scheme}://{parsed.netloc}{prefix}"
    return scheme, parsed.hostname, port, prefix, canonical


def _build_ssl_context(scheme: str, ca_cert: str | os.PathLike | None) -> ssl.SSLContext | None:
    if scheme != "https":
        return None
    if ca_cert:
        cert_path = Path(ca_cert).expanduser().resolve()
        if not cert_path.is_file():
            raise ValueError(f"CA certificate file not found: {cert_path}")
        return ssl.create_default_context(cafile=str(cert_path))
    return ssl.create_default_context()


def _parse_api_error(status: int, body: bytes) -> tuple[str, str | None]:
    text = body.decode("utf-8", errors="replace").strip()
    try:
        payload = json.loads(text) if text else {}
    except json.JSONDecodeError:
        payload = {}
    err = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(err, dict):
        message = err.get("message") or text or f"HTTP {status}"
        code = err.get("code") or err.get("type")
        return str(message), str(code) if code is not None else None
    return text or f"HTTP {status}", None


def _map_http_error(status: int, message: str, api_code: str | None) -> TranslationError:
    if status in (400, 413, 422, 429) or api_code in _INPUT_ERROR_CODES:
        return TranslationError(-1, message, api_code=api_code)
    return TranslationError(-3, f"OpenAI API error (HTTP {status}): {message}", api_code=api_code)


def translation_prompt(text: str, source: str, target: str) -> str:
    if source not in LANGUAGES or target not in LANGUAGES or source == target:
        raise TranslationError(-1, "Choose two different supported languages")
    if not isinstance(text, str) or not text.strip():
        raise TranslationError(-1, "Provide nonempty text")
    if "zh" in (source, target):
        return (
            f"将以下文本翻译为{LANGUAGES_ZH[target]}，"
            f"注意只需要输出翻译后的结果，不要额外解释：\n\n{text}"
        )
    return (
        f"Translate the following text into {LANGUAGES[target]}. Note that you should only "
        f"output the translated result without any additional explanation:\n\n{text}"
    )


class Translator:
    def __init__(
        self,
        api_base: str = DEFAULT_API_BASE,
        *,
        api_key: str | None = None,
        ca_cert: str | os.PathLike | None = None,
        connect_timeout: float = 10.0,
        request_timeout: float = 120.0,
    ):
        scheme, host, port, prefix, canonical = _normalize_api_base(api_base)
        self._scheme = scheme
        self._host = host
        self._port = port
        self._prefix = prefix
        self.api_base = canonical
        self._api_key = api_key if api_key else None
        self._ssl_context = _build_ssl_context(scheme, ca_cert)
        self._connect_timeout = float(connect_timeout)
        self._request_timeout = float(request_timeout)
        self._cancel = threading.Event()
        self._conn_lock = threading.Lock()
        self._active_conn: http.client.HTTPConnection | None = None

        health = self._get_json(f"{self._prefix}/health")
        status = health.get("status") if isinstance(health, dict) else None
        if status not in (None, "ok"):
            raise TranslationError(-2, f"OpenAI API backend is not ready (status: {status})")

        models = self._get_json(f"{self._prefix}/v1/models")
        data = models.get("data") if isinstance(models, dict) else None
        if not isinstance(data, list) or not data or not isinstance(data[0], dict) or not data[0].get("id"):
            raise TranslationError(-2, f"OpenAI API at {self.api_base} returned no available models")
        self.model_id = str(data[0]["id"])

        caps: dict = {}
        try:
            ext = self._get_json(f"{self._prefix}/v1/edge_extension/model")
            if isinstance(ext, dict) and isinstance(ext.get("capabilities"), dict):
                caps = ext["capabilities"]
        except TranslationError:
            caps = {}

        context_capacity = int(caps.get("context_capacity", 8192))
        context_usable = int(caps.get("context_usable_tokens", 8160))
        async_init = bool(caps.get("async_init", False))
        self.info = {
            "version": "2.0.0",
            "model": self.model_id,
            "api_base": self.api_base,
            "languages": dict(LANGUAGES),
            "context_tokens": context_capacity,
            "context_usable_tokens": context_usable,
            "max_input_tokens": context_usable - 1,
            "streaming": True,
            "async_init": async_init,
            "generation": dict(DEMO_GENERATION),
        }

    def _open_connection(self, timeout: float) -> http.client.HTTPConnection:
        if self._scheme == "https":
            return http.client.HTTPSConnection(
                self._host,
                self._port,
                timeout=timeout,
                context=self._ssl_context,
            )
        return http.client.HTTPConnection(self._host, self._port, timeout=timeout)

    def _headers(self, *, accept: str = "application/json", content_type: str | None = None) -> dict[str, str]:
        headers = {"Accept": accept}
        if content_type:
            headers["Content-Type"] = content_type
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _get_json(self, path: str) -> dict:
        conn = self._open_connection(self._connect_timeout)
        try:
            conn.request("GET", path, headers=self._headers())
            resp = conn.getresponse()
            body = resp.read()
        except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
            raise TranslationError(-2, f"Cannot reach OpenAI API at {self.api_base}: {exc}") from exc
        finally:
            conn.close()
        if resp.status != 200:
            msg, api_code = _parse_api_error(resp.status, body)
            raise TranslationError(-2, f"OpenAI API {path} failed (HTTP {resp.status}): {msg}", api_code=api_code)
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TranslationError(-2, f"Invalid JSON response from {self.api_base}{path}") from exc

    def count_prompt_tokens(self, text: str, source: str, target: str) -> int:
        """Conservative local token budget estimate without loading a local tokenizer."""
        prompt = translation_prompt(text, source, target)
        return max(len(prompt), len(prompt.encode("utf-8")) // 2) + 64

    def translate(self, text: str, source: str, target: str, on_chunk=None):
        self._cancel.clear()
        prompt = translation_prompt(text, source, target)
        payload = json.dumps(
            {
                "model": self.model_id,
                "input": prompt,
                "store": False,
                "stream": True,
                "timings": True,
                "temperature": DEMO_GENERATION["temperature"],
                "top_p": DEMO_GENERATION["top_p"],
                "top_k": DEMO_GENERATION["top_k"],
                "repetition_penalty": DEMO_GENERATION["repetition_penalty"],
            },
            ensure_ascii=False,
        ).encode("utf-8")

        started = time.monotonic()
        first_token_at: float | None = None
        chunks: list[str] = []
        finish_reason = "stop"
        terminal_response: dict = {}

        conn = self._open_connection(self._request_timeout)
        with self._conn_lock:
            self._active_conn = conn
        try:
            conn.request(
                "POST",
                f"{self._prefix}/v1/responses",
                body=payload,
                headers=self._headers(accept="text/event-stream", content_type="application/json"),
            )
            resp = conn.getresponse()
            if resp.status != 200:
                body = resp.read()
                msg, api_code = _parse_api_error(resp.status, body)
                raise _map_http_error(resp.status, msg, api_code)

            event_name: str | None = None
            data_lines: list[str] = []
            stream_done = False

            while not stream_done:
                if self._cancel.is_set():
                    finish_reason = "cancelled"
                    break
                raw_line = resp.readline()
                if not raw_line:
                    break
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if not line:
                    if not data_lines:
                        event_name = None
                        continue
                    data_str = "\n".join(data_lines)
                    data_lines.clear()
                    if data_str == "[DONE]":
                        break
                    try:
                        event_data = json.loads(data_str)
                    except json.JSONDecodeError:
                        event_name = None
                        continue
                    kind = event_data.get("type") or event_name
                    event_name = None

                    if kind == "response.output_text.delta":
                        delta = event_data.get("delta")
                        if isinstance(delta, str) and delta:
                            if first_token_at is None:
                                first_token_at = time.monotonic()
                            chunks.append(delta)
                            if on_chunk:
                                on_chunk(delta)
                    elif kind == "response.completed":
                        terminal_response = event_data.get("response") or {}
                        finish_reason = "stop"
                        stream_done = True
                    elif kind == "response.incomplete":
                        terminal_response = event_data.get("response") or {}
                        finish_reason = "length"
                        stream_done = True
                    elif kind in ("response.failed", "error"):
                        err_obj = (
                            (event_data.get("response") or {}).get("error")
                            or event_data.get("error")
                            or {}
                        )
                        msg = err_obj.get("message") if isinstance(err_obj, dict) else None
                        api_code = err_obj.get("code") if isinstance(err_obj, dict) else None
                        code = -1 if api_code in _INPUT_ERROR_CODES else -3
                        raise TranslationError(code, str(msg or "Translation stream failed"), api_code=api_code)
                    continue

                if line.startswith(":"):
                    continue
                if line.startswith("event:"):
                    event_name = line[6:].strip()
                elif line.startswith("data:"):
                    data_lines.append(line[5:].lstrip())
        except TranslationError:
            raise
        except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
            if self._cancel.is_set():
                finish_reason = "cancelled"
            else:
                raise TranslationError(-3, f"OpenAI API connection error: {exc}") from exc
        finally:
            with self._conn_lock:
                if self._active_conn is conn:
                    self._active_conn = None
            try:
                conn.close()
            except OSError:
                pass

        if self._cancel.is_set():
            finish_reason = "cancelled"

        ended = time.monotonic()
        elapsed_ms = max(0.0, (ended - started) * 1000.0)
        local_first_ms = ((first_token_at - started) * 1000.0) if first_token_at is not None else elapsed_ms
        local_decode_ms = ((ended - first_token_at) * 1000.0) if first_token_at is not None else 0.0

        usage = terminal_response.get("usage") if isinstance(terminal_response, dict) else None
        timings = terminal_response.get("timings") if isinstance(terminal_response, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        timings = timings if isinstance(timings, dict) else {}

        prompt_tokens = int(usage.get("input_tokens") or timings.get("prefill_tokens") or 0)
        generated_tokens = int(usage.get("output_tokens") or timings.get("decode_tokens") or 0)
        first_token_ms = float(timings["ttft_ms"]) if timings.get("ttft_ms") is not None else local_first_ms
        tokens_per_second = float(timings.get("decode_tokens_per_second") or 0.0)
        if generated_tokens > 0 and tokens_per_second > 0:
            generation_ms = (generated_tokens / tokens_per_second) * 1000.0
        else:
            generation_ms = local_decode_ms if local_decode_ms > 0 else max(0.0, elapsed_ms - first_token_ms)
            if generated_tokens > 0 and generation_ms > 0 and tokens_per_second == 0.0:
                tokens_per_second = generated_tokens / (generation_ms / 1000.0)

        text_out = "".join(chunks)
        if not text_out and isinstance(terminal_response, dict):
            for item in terminal_response.get("output") or []:
                if isinstance(item, dict) and item.get("type") == "message":
                    for part in item.get("content") or []:
                        if isinstance(part, dict) and part.get("type") == "output_text" and part.get("text"):
                            text_out += part["text"]

        return {
            "text": text_out,
            "finish_reason": finish_reason,
            "cancelled": finish_reason == "cancelled",
            "stats": {
                "prompt_tokens": prompt_tokens,
                "generated_tokens": generated_tokens,
                "first_token_ms": first_token_ms,
                "generation_ms": generation_ms,
                "tokens_per_second": tokens_per_second,
            },
        }

    def abort(self):
        self._cancel.set()
        with self._conn_lock:
            conn = self._active_conn
        if conn is not None:
            sock = getattr(conn, "sock", None)
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            try:
                conn.close()
            except OSError:
                pass

    def close(self):
        self.abort()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
