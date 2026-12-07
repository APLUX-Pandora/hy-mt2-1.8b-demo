"""ctypes binding for Hy-MT2-1.8B v2.0.0 C ABI (G8.6, concurrent, async_init)."""
from __future__ import annotations

import ctypes as C
from functools import lru_cache
import json
import os
from pathlib import Path
from types import MappingProxyType
from typing import Any

from pandora_runtime import load_library as load_runtime_library

from . import _runtime
from ._generation import (
    AuthorizationError,
    BackendError,
    BusyError,
    ClosedError,
    GenerationResult,
    GenerationStream,
    InputError,
    InternalError,
    ResourceError,
    UnsupportedFeatureError,
    build_request_payload,
)
from ._package import resolve_model_dir

_RUNTIME_ABI = 5
_HY_ABI_VERSION = 2

_STATUS_MAP = {
    1: (InputError, None),
    2: (UnsupportedFeatureError, None),
    3: (BusyError, None),
    4: (ClosedError, None),
    5: (ResourceError, None),
    6: (AuthorizationError, None),
    7: (BackendError, None),
    8: (InternalError, None),
    9: (InputError, "context_length_exceeded"),
}


@lru_cache(maxsize=1)
def _matched_library() -> C.CDLL:
    selected = Path(__file__).with_name("_runtime") / "libhy_mt2.so"
    if not selected.is_file():
        raise ResourceError("Installed SDK is missing its matched native library")
    try:
        pairing = json.loads(selected.with_name("native-library.json").read_text(encoding="utf-8"))
        expected_version = pairing["sdk_version"]
        expected_abi = pairing["runtime_abi"]
        if not isinstance(expected_version, str) or not expected_version or type(expected_abi) is not int:
            raise ValueError("invalid SDK version or Runtime ABI")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise InternalError("Invalid installed native SDK pairing metadata") from exc
    if expected_abi != _RUNTIME_ABI:
        raise InternalError(f"Native SDK Runtime ABI mismatch (expected {_RUNTIME_ABI}, found {expected_abi})")
    load_runtime_library()
    lib = C.CDLL(str(selected))
    _bind_signatures(lib)
    raw_version = lib.hy_mt2_version()
    version = raw_version.decode("utf-8", "replace") if raw_version else None
    if version != expected_version:
        raise InternalError(f"Native SDK version mismatch (expected {expected_version!r}, found {version!r})")
    return lib


def _bind_signatures(lib: C.CDLL) -> None:
    sigs = {
        "hy_mt2_version": ([], C.c_char_p),
        "hy_mt2_last_error": ([], C.c_char_p),
        "hy_mt2_free_string": ([C.c_void_p], None),
        "hy_mt2_model_open": ([C.c_char_p, C.c_void_p, C.c_char_p, C.POINTER(C.c_void_p)], C.c_int),
        "hy_mt2_model_close": ([C.c_void_p], C.c_int),
        "hy_mt2_model_query_json": ([C.c_void_p, C.POINTER(C.c_void_p)], C.c_int),
        "hy_mt2_model_count_tokens_json": ([C.c_void_p, C.c_char_p, C.POINTER(C.c_void_p)], C.c_int),
        "hy_mt2_generate_json": ([C.c_void_p, C.c_char_p, C.POINTER(C.c_void_p)], C.c_int),
        "hy_mt2_stream_start_json": ([C.c_void_p, C.c_char_p, C.POINTER(C.c_void_p)], C.c_int),
        "hy_mt2_stream_next_json": ([C.c_void_p, C.POINTER(C.c_void_p)], C.c_int),
        "hy_mt2_stream_cancel": ([C.c_void_p], C.c_int),
        "hy_mt2_stream_close": ([C.c_void_p], C.c_int),
    }
    for name, (argtypes, restype) in sigs.items():
        fn = getattr(lib, name)
        fn.argtypes = argtypes
        fn.restype = restype


def _raise_native(lib: C.CDLL, status: int, operation: str) -> None:
    raw = lib.hy_mt2_last_error()
    msg = raw.decode("utf-8", "replace") if raw else f"{operation} failed ({status})"
    cls, code = _STATUS_MAP.get(status, (InternalError, None))
    raise cls(msg, native_code=status, operation=operation, code=code)


def _take_json(lib: C.CDLL, ptr: C.c_void_p) -> dict[str, Any]:
    try:
        raw = C.string_at(ptr)
        return json.loads(raw.decode("utf-8"))
    finally:
        lib.hy_mt2_free_string(ptr)


class LanguageModel:
    """Stateless single-turn Hy-MT2-1.8B translation model (LM v2)."""

    def __init__(
        self,
        model_dir: str | os.PathLike | None,
        *,
        runtime: _runtime.Runtime | None = None,
        max_concurrency: int = 1,
        async_init: bool = False,
    ):
        self._pid = os.getpid()
        self._handle: C.c_void_p | None = None
        self.runtime = runtime

        if type(max_concurrency) is not int or max_concurrency <= 0:
            raise InputError("max_concurrency must be a positive integer")
        if type(async_init) is not bool:
            raise InputError("async_init must be a boolean")
        if runtime is not None and not isinstance(runtime, _runtime.Runtime):
            raise InputError("runtime must be this SDK's Runtime or None")

        try:
            self.model_dir = resolve_model_dir(model_dir)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ResourceError("Invalid model package: " + str(exc), operation="from_pretrained") from exc

        self._lib: C.CDLL = _matched_library()
        opts = json.dumps({"max_concurrency": max_concurrency, "async_init": async_init}).encode("utf-8")
        out = C.c_void_p()
        directory = str(self.model_dir).encode("utf-8")
        if runtime is None:
            st = self._lib.hy_mt2_model_open(directory, None, opts, C.byref(out))
        else:
            with runtime.borrow_handle() as rt_handle:
                st = self._lib.hy_mt2_model_open(directory, rt_handle, opts, C.byref(out))
        if st != 0 or not out.value:
            _raise_native(self._lib, st, "from_pretrained")
        self._handle = out

        info = self._query_info()
        caps = {
            "model_id": info.get("model_id", "Hy-MT2-1.8B"),
            "target": info.get("target", ""),
            "inputs": tuple(info.get("inputs", ("text",))),
            "outputs": tuple(info.get("outputs", ("text",))),
            "streaming": bool(info.get("streaming", True)),
            "multi_turn": False,
            "cross_turn_cache": False,
            "cache_seed_history": False,
            "cache_snapshot": False,
            "cache_rebuild": False,
            "cache_reset": False,
            "cache_query": False,
            "cache_turn_rollback": False,
            "cache_output_mode_bound": False,
            "thinking": False,
            "default_system_prompt": str(info.get("default_system_prompt", "")),
            "token_count": bool(info.get("token_count", True)),
            "generation_statistics": bool(info.get("generation_statistics", True)),
            "context_capacity": int(info["context_capacity"]),
            "context_usable_tokens": int(info["context_usable_tokens"]),
            "generation_parameters": tuple(info["generation_parameters"]),
            "max_concurrency": int(info["max_concurrency"]),
            "async_init": bool(info["async_init"]),
            "tools": False,
            "response_format": tuple(info.get("response_format", ("text",))),
        }
        self._capabilities = MappingProxyType(caps)
        self._init_ms = float(info.get("init_ms", 0.0))

    @classmethod
    def from_pretrained(
        cls,
        model_dir: str | os.PathLike | None,
        *,
        runtime: _runtime.Runtime | None = None,
        max_concurrency: int = 1,
        async_init: bool = False,
    ) -> "LanguageModel":
        return cls(model_dir, runtime=runtime, max_concurrency=max_concurrency, async_init=async_init)

    def _check_open(self) -> None:
        if os.getpid() != self._pid:
            raise ClosedError("Model inherited through fork; initialize after spawn/exec")
        if self._handle is None or not self._handle.value:
            raise ClosedError("Model is closed")

    def _query_info(self) -> dict[str, Any]:
        self._check_open()
        out = C.c_void_p()
        st = self._lib.hy_mt2_model_query_json(self._handle, C.byref(out))
        if st != 0:
            _raise_native(self._lib, st, "query")
        return _take_json(self._lib, out)

    @property
    def capabilities(self) -> MappingProxyType:
        self._check_open()
        return self._capabilities

    @property
    def max_concurrency(self) -> int:
        self._check_open()
        return int(self._capabilities["max_concurrency"])

    def count_tokens(
        self,
        messages: Any,
        *,
        thinking: bool = False,
        return_audio: bool = False,
        past_key_values: Any = None,
        max_new_tokens: int | None = None,
    ) -> dict[str, Any]:
        self._check_open()
        payload = build_request_payload(
            messages,
            max_new_tokens=max_new_tokens,
            thinking=thinking,
            return_audio=return_audio,
            past_key_values=past_key_values,
            count_only=True,
        )
        out = C.c_void_p()
        st = self._lib.hy_mt2_model_count_tokens_json(
            self._handle, json.dumps(payload, ensure_ascii=False).encode("utf-8"), C.byref(out)
        )
        if st != 0:
            _raise_native(self._lib, st, "count_tokens")
        return _take_json(self._lib, out)

    def generate_stream(
        self,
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
        thinking: bool = False,
        return_audio: bool = False,
        past_key_values: Any = None,
    ) -> GenerationStream:
        self._check_open()
        payload = build_request_payload(
            messages,
            max_new_tokens=max_new_tokens,
            do_sample=do_sample,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            repetition_penalty=repetition_penalty,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            seed=seed,
            thinking=thinking,
            return_audio=return_audio,
            past_key_values=past_key_values,
        )
        stream_handle = C.c_void_p()
        st = self._lib.hy_mt2_stream_start_json(
            self._handle, json.dumps(payload, ensure_ascii=False).encode("utf-8"), C.byref(stream_handle)
        )
        if st != 0 or not stream_handle.value:
            _raise_native(self._lib, st, "generate_stream")
        return GenerationStream(self, stream_handle)

    def generate(
        self,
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
        thinking: bool = False,
        return_audio: bool = False,
        past_key_values: Any = None,
    ) -> GenerationResult:
        with self.generate_stream(
            messages,
            max_new_tokens=max_new_tokens,
            do_sample=do_sample,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            repetition_penalty=repetition_penalty,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            seed=seed,
            thinking=thinking,
            return_audio=return_audio,
            past_key_values=past_key_values,
        ) as stream:
            for _ in stream:
                pass
            return stream.result

    def _stream_next(self, stream_handle: C.c_void_p) -> dict[str, Any] | None:
        out = C.c_void_p()
        st = self._lib.hy_mt2_stream_next_json(stream_handle, C.byref(out))
        if st != 0:
            _raise_native(self._lib, st, "stream_next")
        if not out.value:
            return None
        return _take_json(self._lib, out)

    def _stream_cancel(self, stream_handle: C.c_void_p) -> None:
        self._lib.hy_mt2_stream_cancel(stream_handle)

    def _stream_close(self, stream_handle: C.c_void_p) -> None:
        st = self._lib.hy_mt2_stream_close(stream_handle)
        if st != 0:
            _raise_native(self._lib, st, "stream_close")

    def close(self) -> None:
        if os.getpid() != self._pid:
            raise ClosedError("Model inherited through fork; initialize after spawn/exec")
        if self._handle is None or not self._handle.value:
            return
        st = self._lib.hy_mt2_model_close(self._handle)
        if st != 0:
            _raise_native(self._lib, st, "close")
        self._handle = None

    def __enter__(self) -> "LanguageModel":
        self._check_open()
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
