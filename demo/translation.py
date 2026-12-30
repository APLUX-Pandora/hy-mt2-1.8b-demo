"""In-process translation engine backed directly by pandora_hy_mt2_1_8b.LanguageModel."""
from __future__ import annotations

import os
from pathlib import Path
import threading
import time

from pandora_hy_mt2_1_8b import (
    GenerationError,
    InputError,
    LanguageModel,
    UnsupportedFeatureError,
)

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


class TranslationError(RuntimeError):
    def __init__(self, code: int, message: str, *, api_code: str | None = None):
        super().__init__(message)
        self.code = code
        self.api_code = api_code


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
        model_file: str | os.PathLike[str],
        *,
        context_length: int | str = "auto",
        kv_cache_type: str = "auto",
        max_concurrency: int = 1,
        async_init: bool = True,
        load_threads: int = 3,
    ):
        mf = Path(os.fspath(model_file))
        if not mf.is_file():
            raise TranslationError(-2, f"PNPU model file not found: {mf}")
        self.model_file = str(mf)
        self._cancel = threading.Event()
        self._stream_lock = threading.Lock()
        self._active_stream = None
        try:
            self._model = LanguageModel.from_pretrained(
                mf,
                context_length=context_length,
                kv_cache_type=kv_cache_type,
                max_concurrency=max_concurrency,
                async_init=async_init,
                load_threads=load_threads,
            )
        except GenerationError as exc:
            code = -1 if isinstance(exc, (InputError, UnsupportedFeatureError)) else -2
            raise TranslationError(code, str(exc), api_code=getattr(exc, "code", None)) from exc

        caps = dict(self._model.capabilities)
        context_capacity = int(caps.get("context_capacity", 8192))
        context_usable = int(caps.get("context_usable_tokens", context_capacity - 2))
        self.info = {
            "version": "2.0.0",
            "model": "Hy-MT2-1.8B",
            "backend": "pnpu",
            "model_file": self.model_file,
            "languages": dict(LANGUAGES),
            "context_tokens": context_capacity,
            "context_usable_tokens": context_usable,
            "max_input_tokens": context_usable - 1,
            "streaming": True,
            "async_init": bool(caps.get("async_init", async_init)),
            "kv_cache_type": caps.get("kv_cache_type", "q8_0"),
            "generation": dict(DEMO_GENERATION),
        }

    def count_prompt_tokens(self, text: str, source: str, target: str) -> int:
        prompt = translation_prompt(text, source, target)
        try:
            plan = self._model.count_tokens([{"role": "user", "content": prompt}])
            return int(plan["input_tokens"])
        except GenerationError as exc:
            code = -1 if isinstance(exc, (InputError, UnsupportedFeatureError)) else -3
            raise TranslationError(code, str(exc), api_code=getattr(exc, "code", None)) from exc

    def translate(self, text: str, source: str, target: str, on_chunk=None):
        self._cancel.clear()
        prompt = translation_prompt(text, source, target)
        messages = [{"role": "user", "content": prompt}]
        started = time.monotonic()
        first_token_at: float | None = None
        chunks: list[str] = []
        finish_reason = "stop"
        stats_raw: dict = {}

        try:
            stream = self._model.generate_stream(
                messages,
                do_sample=True,
                temperature=0.7,
                top_p=0.6,
                top_k=20,
                repetition_penalty=1.05,
            )
        except GenerationError as exc:
            code = -1 if isinstance(exc, (InputError, UnsupportedFeatureError)) else -3
            raise TranslationError(code, str(exc), api_code=getattr(exc, "code", None)) from exc

        with self._stream_lock:
            self._active_stream = stream
            already_cancelled = self._cancel.is_set()
        try:
            if already_cancelled:
                finish_reason = "cancelled"
            else:
                for update in stream:
                    if self._cancel.is_set():
                        finish_reason = "cancelled"
                        break
                    if update.delta:
                        if first_token_at is None:
                            first_token_at = time.monotonic()
                        chunks.append(update.delta)
                        if on_chunk:
                            on_chunk(update.delta)
                    if update.finish_reason is not None:
                        finish_reason = update.finish_reason
                if not self._cancel.is_set():
                    res = stream.result
                    finish_reason = res.finish_reason
                    if res.statistics:
                        stats_raw = dict(res.statistics)
        except GenerationError as exc:
            if self._cancel.is_set():
                finish_reason = "cancelled"
            else:
                code = -1 if isinstance(exc, (InputError, UnsupportedFeatureError)) else -3
                raise TranslationError(code, str(exc), api_code=getattr(exc, "code", None)) from exc
        finally:
            with self._stream_lock:
                if self._active_stream is stream:
                    self._active_stream = None
            stream.close()

        if self._cancel.is_set():
            finish_reason = "cancelled"

        ended = time.monotonic()
        elapsed_ms = max(0.0, (ended - started) * 1000.0)
        local_first_ms = ((first_token_at - started) * 1000.0) if first_token_at is not None else elapsed_ms
        local_decode_ms = ((ended - first_token_at) * 1000.0) if first_token_at is not None else 0.0

        prompt_tokens = int(stats_raw.get("context_tokens") or stats_raw.get("new_prefill_tokens") or 0)
        generated_tokens = int(stats_raw.get("generated_tokens") or 0)
        first_token_ms = float(stats_raw["lm_ttft_ms"]) if stats_raw.get("lm_ttft_ms") is not None else local_first_ms
        tokens_per_second = float(stats_raw.get("decode_tokens_per_second") or 0.0)
        if generated_tokens > 0 and tokens_per_second > 0:
            generation_ms = (generated_tokens / tokens_per_second) * 1000.0
        else:
            generation_ms = local_decode_ms if local_decode_ms > 0 else max(0.0, elapsed_ms - first_token_ms)
            if generated_tokens > 0 and generation_ms > 0 and tokens_per_second == 0.0:
                tokens_per_second = generated_tokens / (generation_ms / 1000.0)

        return {
            "text": "".join(chunks),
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
        with self._stream_lock:
            stream = self._active_stream
            if stream is not None and self._model is not None:
                try:
                    handle = getattr(stream, "_handle", None)
                    if handle is not None:
                        self._model._stream_cancel(handle)
                except Exception:
                    pass

    def close(self):
        self.abort()
        if self._model is not None:
            try:
                self._model.close()
            finally:
                self._model = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
