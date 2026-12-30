#ifndef HY_MT2_H
#define HY_MT2_H

#include <stddef.h>
#include <stdint.h>
#include "pandora_runtime.h"

#if defined(_WIN32)
#define HY_MT2_API __declspec(dllexport)
#else
#define HY_MT2_API __attribute__((visibility("default")))
#endif

#define HY_MT2_VERSION_MAJOR 2
#define HY_MT2_VERSION_MINOR 0
#define HY_MT2_VERSION_PATCH 0
#define HY_MT2_VERSION "2.0.0"
#define HY_MT2_ABI_VERSION 2

#ifdef __cplusplus
extern "C" {
#endif

typedef enum hy_mt2_status {
    HY_MT2_OK = 0,
    HY_MT2_ERR_INVALID_ARGUMENT = 1,
    HY_MT2_ERR_UNSUPPORTED = 2,
    HY_MT2_ERR_BUSY = 3,
    HY_MT2_ERR_CLOSED = 4,
    HY_MT2_ERR_RESOURCE = 5,
    HY_MT2_ERR_AUTHORIZATION = 6,
    HY_MT2_ERR_BACKEND = 7,
    HY_MT2_ERR_INTERNAL = 8,
    HY_MT2_ERR_CONTEXT_LENGTH_EXCEEDED = 9
} hy_mt2_status_t;

typedef struct hy_mt2_model hy_mt2_model_t;
typedef struct hy_mt2_stream hy_mt2_stream_t;

/* Library version string (statically allocated, do not free). */
HY_MT2_API const char *hy_mt2_version(void);

/* Thread-local last error message (borrowed until next API call on this thread). */
HY_MT2_API const char *hy_mt2_last_error(void);

/* Free a heap-allocated UTF-8 JSON string returned by this library. NULL is a no-op. */
HY_MT2_API void hy_mt2_free_string(char *str);

/* Open a Hy-MT2-1.8B encrypted .pnpu model from `model_file`.
 * `runtime` may be NULL to use the default SDK Runtime (CPU default, burst, device 0).
 * `options_json` may be NULL or a JSON object with optional fields:
 *   - "model_file": explicit path to an encrypted .pnpu file (overrides `model_file` when provided)
 *   - "context_length": "auto" (default 8192) or integer >= 512 up to model train_ctx
 *   - "kv_cache_type": "auto" (default, resolves to "q8_0"), "q8_0", or "f16"
 *   - "max_concurrency": positive integer in 1..64 (default 1)
 *   - "async_init": boolean (default true; non-boolean returns HY_MT2_ERR_INVALID_ARGUMENT)
 *   - "load_threads": positive integer in 1..16 (default 3 when async_init is true)
 * On failure, `*out_model` is set to NULL. */
HY_MT2_API hy_mt2_status_t hy_mt2_model_open(
    const char *model_file,
    pandora_runtime_t *runtime,
    const char *options_json,
    hy_mt2_model_t **out_model);

/* Close and release a model handle. Safe to pass NULL.
 * Returns HY_MT2_ERR_BUSY if any stream or generation is still active. */
HY_MT2_API hy_mt2_status_t hy_mt2_model_close(hy_mt2_model_t *model);

/* Query model capabilities, runtime settings, async_init, max_concurrency and dynamic context limits as JSON.
 * Caller frees `*out_json` with `hy_mt2_free_string`. */
HY_MT2_API hy_mt2_status_t hy_mt2_model_query_json(
    hy_mt2_model_t *model,
    char **out_json);

/* Count tokens for a single-turn message request JSON without running inference.
 * Returns JSON with: fits, input_tokens, cached_tokens, new_prefill_tokens,
 * context_capacity, context_usable_tokens, reserved_output_tokens.
 * Caller frees `*out_json` with `hy_mt2_free_string`. */
HY_MT2_API hy_mt2_status_t hy_mt2_model_count_tokens_json(
    hy_mt2_model_t *model,
    const char *request_json,
    char **out_json);

/* Run synchronous single-turn generation. Thread-safe up to `max_concurrency`.
 * Request JSON fields:
 *   - "messages": array with optional leading system message + one user message (text only)
 *   - optional: "max_new_tokens" (positive int or null for unlimited), "do_sample" (bool),
 *     "temperature", "top_p", "top_k", "repetition_penalty", "presence_penalty",
 *     "frequency_penalty", "seed", "prefill_error_threshold" (int 0..99, default 0)
 * Omitted/null parameters use unified LM defaults (greedy, seed 42, unlimited output).
 * Returns JSON with: text, thinking (""), finish_reason ("stop"|"length"|"cancelled"), statistics.
 * Caller frees `*out_json` with `hy_mt2_free_string`. */
HY_MT2_API hy_mt2_status_t hy_mt2_generate_json(
    hy_mt2_model_t *model,
    const char *request_json,
    char **out_json);

/* Start asynchronous streaming single-turn generation. Thread-safe up to `max_concurrency`. */
HY_MT2_API hy_mt2_status_t hy_mt2_stream_start_json(
    hy_mt2_model_t *model,
    const char *request_json,
    hy_mt2_stream_t **out_stream);

/* Pull the next stream event as JSON.
 * Returns HY_MT2_OK with `*out_event_json != NULL` for each event (non-final and one final event).
 * Returns HY_MT2_OK with `*out_event_json == NULL` once the stream has ended cleanly.
 * Returns non-OK on stream error. Caller frees `*out_event_json` with `hy_mt2_free_string`. */
HY_MT2_API hy_mt2_status_t hy_mt2_stream_next_json(
    hy_mt2_stream_t *stream,
    char **out_event_json);

/* Request cancellation of an in-flight stream. Thread-safe. */
HY_MT2_API hy_mt2_status_t hy_mt2_stream_cancel(hy_mt2_stream_t *stream);

/* Cancel (if still running), wait for completion, and free the stream. Safe to pass NULL. */
HY_MT2_API hy_mt2_status_t hy_mt2_stream_close(hy_mt2_stream_t *stream);

#ifdef __cplusplus
}
#endif

#endif /* HY_MT2_H */
