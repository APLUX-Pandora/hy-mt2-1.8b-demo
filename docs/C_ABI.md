# C ABI

`sdk/include/hy_mt2.h` · `sdk/lib/libhy_mt2.so` · Stateless single-turn translation C API backed by the bundled QNN runtime.

## Build and link

First install the bundled Runtime wheel and activate the SDK environment (`python -m pip install sdk/wheels/pandora_runtime-*.whl` and `python -m pip install ./sdk`; see [SDK installation](../sdk/README.md#install)).

From the Demo root, compile against the shipped header and library; the library carries its QNN runtime:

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

- Every returned JSON string (`out_json`, `out_event_json`) must be released with `hy_mt2_free_string`.
- Every opened stream must be closed with `hy_mt2_stream_close` before `hy_mt2_model_close`; closing a model while streams are active returns `HY_MT2_ERR_BUSY`.
- Requests are single-turn and stateless; no cross-turn KV cache or session state is retained across calls.
- Defaults: `do_sample` is `false` (greedy; explicit `temperature`, `top_p`, or `top_k` require `do_sample: true`), `max_new_tokens` is unlimited (bounded by EOS or `context_usable_tokens - input_tokens`), and total context capacity is `8192` tokens (`8160` usable tokens; inputs exceeding `context_usable_tokens` return `HY_MT2_ERR_CONTEXT_LENGTH_EXCEEDED` without truncation).

## Functions

| Function | Purpose | Returns |
| --- | --- | --- |
| `hy_mt2_version()` | Static library version string (do not free) | `const char *` |
| `hy_mt2_last_error()` | Thread-local diagnostic message for the last failure on this thread | `const char *` |
| `hy_mt2_free_string(char *str)` | Release a heap-allocated UTF-8 JSON string returned by this library (`NULL` is a no-op) | `void` |
| `hy_mt2_model_open(model_dir, runtime, options_json, out_model)` | Load a local model package (`runtime` may be `NULL`; `options_json` accepts `{"max_concurrency": 1, "async_init": false}`) | `hy_mt2_status_t` |
| `hy_mt2_model_close(model)` | Release a model handle and its native resources (`NULL` is a no-op) | `hy_mt2_status_t` |
| `hy_mt2_model_query_json(model, out_json)` | Query model metadata, `max_concurrency`, `async_init`, context limits, and supported generation parameters as JSON | `hy_mt2_status_t` |
| `hy_mt2_model_count_tokens_json(model, request_json, out_json)` | Render a single-turn request and return token counts and `fits` without running inference | `hy_mt2_status_t` |
| `hy_mt2_generate_json(model, request_json, out_json)` | Run a blocking single-turn translation request and return JSON with `text`, `thinking`, `finish_reason`, and `statistics` | `hy_mt2_status_t` |
| `hy_mt2_stream_start_json(model, request_json, out_stream)` | Start an asynchronous streaming single-turn translation request | `hy_mt2_status_t` |
| `hy_mt2_stream_next_json(stream, out_event_json)` | Pull the next streaming event JSON (`*out_event_json == NULL` with `HY_MT2_OK` signals clean end of stream) | `hy_mt2_status_t` |
| `hy_mt2_stream_cancel(stream)` | Cooperatively request cancellation of an in-flight stream | `hy_mt2_status_t` |
| `hy_mt2_stream_close(stream)` | Cancel if still running, wait for completion, and free the stream (`NULL` is a no-op) | `hy_mt2_status_t` |

## Error codes

| Code | Meaning | What the caller should do |
| --- | --- | --- |
| `HY_MT2_OK` (`0`) | Success | Continue normal processing |
| `HY_MT2_ERR_INVALID_ARGUMENT` (`1`) | Invalid parameter, malformed JSON, or invalid sampling combination | Fix request or option fields and retry |
| `HY_MT2_ERR_UNSUPPORTED` (`2`) | Unsupported feature (for example multi-turn history or unsupported modality) | Remove unsupported fields or roles |
| `HY_MT2_ERR_BUSY` (`3`) | Concurrency slots exhausted or active streams still open during close | Retry later or close active streams first |
| `HY_MT2_ERR_CLOSED` (`4`) | Handle is already closed or invalid after fork | Re-open the model in the target process |
| `HY_MT2_ERR_RESOURCE` (`5`) | Missing model files, unsupported SoC target, or allocation failure | Verify model directory and device resources |
| `HY_MT2_ERR_AUTHORIZATION` (`6`) | Protected model package authorization failed | Check device authorization and model package integrity |
| `HY_MT2_ERR_BACKEND` (`7`) | Underlying inference runtime or NPU backend error | Inspect `hy_mt2_last_error()` and ensure no other process holds the NPU |
| `HY_MT2_ERR_INTERNAL` (`8`) | Unexpected internal error | Inspect `hy_mt2_last_error()` and report if persistent |
| `HY_MT2_ERR_CONTEXT_LENGTH_EXCEEDED` (`9`) | Rendered input exceeds `context_usable_tokens` | Shorten input text and retry |

## Threads and ownership

- `hy_mt2_model_t` is thread-safe for concurrent `hy_mt2_model_query_json`, `hy_mt2_model_count_tokens_json`, `hy_mt2_generate_json`, and `hy_mt2_stream_start_json` calls up to `max_concurrency`.
- A `hy_mt2_stream_t` is pulled from one consumer thread via `hy_mt2_stream_next_json`; `hy_mt2_stream_cancel` may be called concurrently from another thread.
- `hy_mt2_last_error()` returns a thread-local borrowed string valid until the next `hy_mt2_*` call on the same thread.
- Every `char *` output from `hy_mt2_model_query_json`, `hy_mt2_model_count_tokens_json`, `hy_mt2_generate_json`, and `hy_mt2_stream_next_json` is owned by the caller and must be freed with `hy_mt2_free_string`.
- If an external `pandora_runtime_t` is passed to `hy_mt2_model_open`, the model retains a reference until `hy_mt2_model_close`.

## Example

A complete program is in [examples/c/translate.c](../examples/c/translate.c).
