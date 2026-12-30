# C ABI

`sdk/include/hy_mt2.h` · `sdk/lib/libhy_mt2.so` · Stateless single-turn translation C API powered by the PNPU backend.

## Build and link

First install the bundled Runtime wheel and activate the SDK environment (`python -m pip install sdk/wheels/pandora_runtime-*.whl` and `python -m pip install ./sdk`; see [SDK installation](../sdk/README.md#install)).

From the Demo root, compile against the shipped header and library:

```bash
runtime_dir=$(python -c "import pathlib,pandora_runtime; print(pathlib.Path(pandora_runtime.__file__).parent)")
cc -std=c99 -I sdk/include your_app.c -L sdk/lib -L"$runtime_dir" -Wl,--no-as-needed -l:libpandora_runtime.so.5 -Wl,--as-needed -Wl,-rpath,"$runtime_dir" -lhy_mt2 -Wl,-rpath,'$ORIGIN/sdk/lib' -o your_app
```

## Lifecycle

```text
hy_mt2_model_open
  ├─ hy_mt2_model_query_json
  ├─ hy_mt2_model_count_tokens_json
  ├─ hy_mt2_generate_json
  └─ hy_mt2_stream_start_json -> hy_mt2_stream_next_json ... -> [hy_mt2_stream_cancel] -> hy_mt2_stream_close
hy_mt2_model_close
```

- `libhy_mt2.so` is a single self-contained native library paired with the 5-architecture DSP skels in `sdk/lib/pnpu/`.
- Every returned JSON string (`out_json`, `out_event_json`) must be released with `hy_mt2_free_string`.
- Every opened stream must be closed with `hy_mt2_stream_close` before `hy_mt2_model_close`; closing a model while streams are active returns `HY_MT2_ERR_BUSY`.
- Requests are single-turn and stateless; no cross-turn KV cache is retained across calls.
- Context capacity is dynamic (default `8192` via `context_length: "auto"`, configurable up to model `train_ctx`). Query `context_capacity` and `context_usable_tokens` via `hy_mt2_model_query_json` or `hy_mt2_model_count_tokens_json`.

## Functions

| Function | Purpose | Returns |
| --- | --- | --- |
| `hy_mt2_version()` | Static library version string (do not free) | `const char *` |
| `hy_mt2_last_error()` | Thread-local diagnostic message for the last failure on this thread | `const char *` |
| `hy_mt2_free_string(char *str)` | Release a heap-allocated UTF-8 JSON string (`NULL` is a no-op) | `void` |
| `hy_mt2_model_open(model_file, runtime, options_json, out_model)` | Load an encrypted `.pnpu` model (`runtime` may be `NULL`; see options below) | `hy_mt2_status_t` |
| `hy_mt2_model_close(model)` | Release a model handle and its native resources (`NULL` is a no-op) | `hy_mt2_status_t` |
| `hy_mt2_model_query_json(model, out_json)` | Query capabilities, dynamic context limits, `max_concurrency`, `async_init`, and `generation_parameters` as JSON | `hy_mt2_status_t` |
| `hy_mt2_model_count_tokens_json(model, request_json, out_json)` | Render a single-turn request and return token counts and `fits` without running inference | `hy_mt2_status_t` |
| `hy_mt2_generate_json(model, request_json, out_json)` | Run a blocking single-turn translation request and return JSON with `text`, `thinking`, `finish_reason`, and `statistics` | `hy_mt2_status_t` |
| `hy_mt2_stream_start_json(model, request_json, out_stream)` | Start an asynchronous streaming single-turn translation request | `hy_mt2_status_t` |
| `hy_mt2_stream_next_json(stream, out_event_json)` | Pull the next streaming event JSON (`*out_event_json == NULL` with `HY_MT2_OK` signals clean end) | `hy_mt2_status_t` |
| `hy_mt2_stream_cancel(stream)` | Cooperatively request cancellation of an in-flight stream | `hy_mt2_status_t` |
| `hy_mt2_stream_close(stream)` | Cancel if still running, wait for completion, and free the stream (`NULL` is a no-op) | `hy_mt2_status_t` |

### `options_json` and `request_json` fields

- `hy_mt2_model_open(..., options_json, ...)` optional fields:
  - `"model_file"`: explicit path to an encrypted `.pnpu` file (overrides `model_file` argument)
  - `"context_length"`: `"auto"` (default `8192`) or integer `>= 512` up to `train_ctx`
  - `"kv_cache_type"`: `"auto"` (default, resolves to `"q8_0"`), `"q8_0"`, or `"f16"`
  - `"max_concurrency"`: positive integer in `1..64` (default `1`)
  - `"async_init"`: boolean (default `true`)
  - `"load_threads"`: positive integer in `1..16` (default `3`)
- `hy_mt2_generate_json` / `hy_mt2_stream_start_json` `request_json` fields:
  - `"messages"`: array with optional leading `system` and one `user` message (text only)
  - Optional sampling & control fields: `"max_new_tokens"`, `"do_sample"`, `"temperature"`, `"top_p"`, `"top_k"`, `"repetition_penalty"`, `"presence_penalty"`, `"frequency_penalty"`, `"seed"`, and `"prefill_error_threshold"` (integer `0..99`, default `0`).

## Error codes

| Code | Meaning | What the caller should do |
| --- | --- | --- |
| `HY_MT2_OK` (`0`) | Success | Continue normal processing |
| `HY_MT2_ERR_INVALID_ARGUMENT` (`1`) | Invalid parameter, malformed JSON, invalid `.pnpu` package, or invalid sampling combination | Fix request, option, or model file and retry |
| `HY_MT2_ERR_UNSUPPORTED` (`2`) | Unsupported feature (for example multi-turn history or unsupported runtime option) | Remove unsupported fields or roles |
| `HY_MT2_ERR_BUSY` (`3`) | Concurrency slots exhausted or active streams still open during close | Retry later or close active streams first |
| `HY_MT2_ERR_CLOSED` (`4`) | Handle is already closed or invalid after fork | Re-open the model in the target process |
| `HY_MT2_ERR_RESOURCE` (`5`) | Missing model file or allocation failure | Verify model file path and device resources |
| `HY_MT2_ERR_AUTHORIZATION` (`6`) | Live Aidlux LMS authorization failed | Check `sudo lms check` and device activation |
| `HY_MT2_ERR_BACKEND` (`7`) | Underlying NPU backend error | Inspect `hy_mt2_last_error()` and ensure no other process holds the NPU |
| `HY_MT2_ERR_INTERNAL` (`8`) | Unexpected internal error | Inspect `hy_mt2_last_error()` and report if persistent |
| `HY_MT2_ERR_CONTEXT_LENGTH_EXCEEDED` (`9`) | Rendered input exceeds `context_usable_tokens` | Shorten or segment input text and retry |

## Threads and ownership

- `hy_mt2_model_t` is thread-safe for concurrent `hy_mt2_model_query_json`, `hy_mt2_model_count_tokens_json`, `hy_mt2_generate_json`, and `hy_mt2_stream_start_json` calls up to `max_concurrency`.
- A `hy_mt2_stream_t` is pulled from one consumer thread via `hy_mt2_stream_next_json`; `hy_mt2_stream_cancel` may be called concurrently from another thread.
- `hy_mt2_last_error()` returns a thread-local borrowed string valid until the next `hy_mt2_*` call on the same thread.
- Every `char *` output is owned by the caller and must be freed with `hy_mt2_free_string`.

## Example

A complete program is in [examples/c/translate.c](../examples/c/translate.c).
