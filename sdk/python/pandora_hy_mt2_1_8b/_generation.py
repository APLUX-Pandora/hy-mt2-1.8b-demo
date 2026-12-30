"""LM v2 exceptions, result types, and streaming primitives for Hy-MT2-1.8B."""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
import threading
from types import MappingProxyType
from typing import Any


class GenerationError(RuntimeError):
    _category = "internal"

    def __init__(self, message: str, *, native_code: int | None = None,
                 operation: str | None = None, code: str | None = None):
        super().__init__(message)
        self.native_code = native_code
        self.operation = operation
        self.code = code

    @property
    def category(self) -> str:
        return self._category


class InputError(GenerationError, ValueError):
    _category = "input"


class UnsupportedFeatureError(GenerationError):
    _category = "unsupported"


class BusyError(GenerationError):
    _category = "busy"


class ClosedError(GenerationError):
    _category = "closed"


class ResourceError(GenerationError):
    _category = "resource"


class AuthorizationError(GenerationError):
    _category = "authorization"


class BackendError(GenerationError):
    _category = "backend"


class InferenceError(BackendError):
    """Backwards-compatible alias for backend inference failures."""
    _category = "backend"


class InternalError(GenerationError):
    _category = "internal"


@dataclass(frozen=True)
class GenerationResult:
    text: str
    finish_reason: str
    thinking: str = ""
    audio: None = None
    statistics: Any = None

    @property
    def is_complete(self) -> bool:
        return self.finish_reason == "stop"


@dataclass(frozen=True)
class GenerationUpdate:
    text: str
    delta: str
    finish_reason: str | None = None
    thinking_delta: str = ""
    audio_delta: None = None

    @property
    def is_final(self) -> bool:
        return self.finish_reason is not None


def _validate_messages(messages: Any) -> list[dict[str, Any]]:
    if not isinstance(messages, (list, tuple)) or not messages:
        raise InputError("messages must be a nonempty list or tuple")
    copied: list[dict[str, Any]] = []
    has_system = False
    has_user = False
    for index, message in enumerate(messages):
        if not isinstance(message, dict) or set(message) != {"role", "content"}:
            raise InputError("Each message requires only role and content")
        role, content = message["role"], message["content"]
        if not isinstance(role, str):
            raise InputError("Message role must be a string")
        if role in ("assistant", "tool"):
            raise UnsupportedFeatureError(
                "Hy-MT2-1.8B is single-turn only and does not accept assistant/tool history"
            )
        if role not in ("system", "user"):
            raise UnsupportedFeatureError(f"Unsupported message role: {role}")
        if isinstance(content, list):
            parts = []
            for item in content:
                if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                    raise InputError("Each content entry requires a string type")
                if item["type"] != "text":
                    raise UnsupportedFeatureError("Hy-MT2-1.8B supports text input only")
                if set(item) != {"type", "text"} or not isinstance(item["text"], str):
                    raise InputError("A text entry requires only type and string text")
                parts.append(item["text"])
            content = "".join(parts)
        if not isinstance(content, str):
            raise InputError("Message content must be a string or list of text entries")
        if "\0" in content:
            raise InputError("Message content must not contain NUL bytes")
        if "<｜" in content or "<|im_" in content:
            raise InputError("Model control markers must not appear in message content")
        if role == "system":
            if index != 0 or has_system:
                raise InputError("system message must appear first at most once")
            has_system = True
        else:
            if has_user:
                raise UnsupportedFeatureError("Hy-MT2-1.8B accepts a single user message only")
            if not content.strip():
                raise InputError("User message content must be non-empty")
            has_user = True
        copied.append({"role": role, "content": content})
    if not has_user:
        raise InputError("Last message must be user")
    return copied


def build_request_payload(
    messages: Any,
    *,
    max_new_tokens: int | None = None,
    do_sample: bool | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    repetition_penalty: float | None = None,
    presence_penalty: float | None = None,
    frequency_penalty: float | None = None,
    seed: int | None = None,
    prefill_error_threshold: int | None = None,
    thinking: bool = False,
    return_audio: bool = False,
    past_key_values: Any = None,
    count_only: bool = False,
) -> dict[str, Any]:
    if type(thinking) is not bool:
        raise InputError("thinking must be a boolean")
    if thinking:
        raise UnsupportedFeatureError("Hy-MT2-1.8B does not support thinking mode")
    if type(return_audio) is not bool:
        raise InputError("return_audio must be a boolean")
    if return_audio:
        raise UnsupportedFeatureError("Hy-MT2-1.8B supports text output only, without audio")
    if past_key_values is not None:
        raise UnsupportedFeatureError("Hy-MT2-1.8B is single-turn only and does not support past_key_values")

    copied = _validate_messages(messages)
    payload: dict[str, Any] = {"messages": copied}

    if max_new_tokens is not None:
        if type(max_new_tokens) is not int or not 1 <= max_new_tokens <= 2147483647:
            raise InputError("max_new_tokens must be a positive integer")
        payload["max_new_tokens"] = max_new_tokens

    if count_only:
        return payload

    if do_sample is not None:
        if type(do_sample) is not bool:
            raise InputError("do_sample must be a boolean")
        payload["do_sample"] = do_sample
    if temperature is not None:
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not math.isfinite(temperature) or temperature <= 0:
            raise InputError("temperature must be a positive finite number")
        payload["temperature"] = float(temperature)
    if top_p is not None:
        if isinstance(top_p, bool) or not isinstance(top_p, (int, float)) or not math.isfinite(top_p) or not (0 < top_p <= 1):
            raise InputError("top_p must be a finite number in (0, 1]")
        payload["top_p"] = float(top_p)
    if top_k is not None:
        if type(top_k) is not int or not 0 <= top_k <= 2147483647:
            raise InputError("top_k must be a non-negative integer")
        if top_k == 1:
            raise InputError("top_k=1 conflicts with sampling; use do_sample=False for greedy decoding")
        payload["top_k"] = top_k
    if repetition_penalty is not None:
        if isinstance(repetition_penalty, bool) or not isinstance(repetition_penalty, (int, float)) or not math.isfinite(repetition_penalty) or repetition_penalty <= 0:
            raise InputError("repetition_penalty must be a positive finite number")
        payload["repetition_penalty"] = float(repetition_penalty)
    if presence_penalty is not None:
        if isinstance(presence_penalty, bool) or not isinstance(presence_penalty, (int, float)) or not math.isfinite(presence_penalty) or not (-2 <= presence_penalty <= 2):
            raise InputError("presence_penalty must be a finite number in [-2, 2]")
        payload["presence_penalty"] = float(presence_penalty)
    if frequency_penalty is not None:
        if isinstance(frequency_penalty, bool) or not isinstance(frequency_penalty, (int, float)) or not math.isfinite(frequency_penalty) or not (-2 <= frequency_penalty <= 2):
            raise InputError("frequency_penalty must be a finite number in [-2, 2]")
        payload["frequency_penalty"] = float(frequency_penalty)
    if seed is not None:
        if type(seed) is not int:
            raise InputError("seed must be an integer")
        payload["seed"] = seed
    if prefill_error_threshold is not None:
        if type(prefill_error_threshold) is not int or not (0 <= prefill_error_threshold <= 99):
            raise InputError("prefill_error_threshold must be an integer in 0..99")
        payload["prefill_error_threshold"] = prefill_error_threshold

    has_sampling_knob = any(k in payload for k in ("temperature", "top_p", "top_k"))
    if has_sampling_knob and payload.get("do_sample") is not True:
        raise InputError("Explicit temperature/top_p/top_k require do_sample=True")

    return payload


class GenerationStream:
    """Thread-safe streaming handle for a single generation request."""

    def __init__(self, model: Any, stream_handle: Any):
        self._pid = os.getpid()
        self._model = model
        self._handle = stream_handle
        self._closed = False
        self._result: GenerationResult | None = None
        self._error: BaseException | None = None
        self._lock = threading.Lock()

    def _check_process(self) -> None:
        if self._pid != os.getpid():
            raise ClosedError("Stream inherited through fork; use spawn/exec")

    def __enter__(self) -> "GenerationStream":
        self._check_process()
        if self._closed:
            raise ClosedError("Generation stream is closed")
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def __iter__(self) -> "GenerationStream":
        return self

    def __next__(self) -> GenerationUpdate:
        self._check_process()
        if not self._lock.acquire(blocking=False):
            raise BusyError("Stream iteration is already active")
        try:
            if self._closed or self._result is not None or self._error is not None:
                raise StopIteration
            event = self._model._stream_next(self._handle)
            if event is None:
                raise StopIteration
            update = GenerationUpdate(
                text=event.get("text", ""),
                delta=event.get("delta", ""),
                finish_reason=event.get("finish_reason"),
                thinking_delta=event.get("thinking_delta", ""),
            )
            if update.is_final:
                stats = event.get("statistics")
                self._result = GenerationResult(
                    text=update.text,
                    finish_reason=update.finish_reason or "stop",
                    thinking=event.get("thinking", ""),
                    audio=None,
                    statistics=MappingProxyType(dict(stats)) if isinstance(stats, dict) else None,
                )
            return update
        except StopIteration:
            raise
        except BaseException as exc:
            self._error = exc
            raise
        finally:
            self._lock.release()

    @property
    def result(self) -> GenerationResult:
        self._check_process()
        if self._error is not None:
            raise InferenceError("Generation failed; no final result") from self._error
        if self._result is None:
            raise BusyError("Generation has no final result yet")
        return self._result

    def close(self) -> None:
        self._check_process()
        if not self._lock.acquire(blocking=False):
            raise BusyError("Wait for active stream iteration before close")
        try:
            if self._closed:
                return
            handle = self._handle
            if handle is not None:
                if self._result is None and self._error is None:
                    self._model._stream_cancel(handle)
                    try:
                        while True:
                            event = self._model._stream_next(handle)
                            if event is None:
                                break
                            if event.get("finish_reason") is not None:
                                stats = event.get("statistics")
                                self._result = GenerationResult(
                                    text=event.get("text", ""),
                                    finish_reason=event["finish_reason"],
                                    thinking=event.get("thinking", ""),
                                    audio=None,
                                    statistics=MappingProxyType(dict(stats)) if isinstance(stats, dict) else None,
                                )
                                break
                    except BaseException as exc:
                        self._error = exc
                self._model._stream_close(handle)
            self._handle = None
            self._closed = True
        finally:
            self._lock.release()
