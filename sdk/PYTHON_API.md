# Python API

`pandora_hy_mt2_1_8b` · Stateless single-turn text translation SDK for Hy-MT2-1.8B (PNPU).

## Quick start

```python
from pandora_hy_mt2_1_8b import LanguageModel

prompt = (
    "将以下文本翻译为英语，"
    "注意只需要输出翻译后的结果，不要额外解释：\n\n"
    "会议明天上午九点半开始，请提前十分钟到达。"
)

with LanguageModel.from_pretrained("models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu") as model:
    result = model.generate(
        [{"role": "user", "content": prompt}],
        do_sample=True,
        temperature=0.7,
        top_p=0.6,
        top_k=20,
        repetition_penalty=1.05,
    )
    print(result.text)
```

## API overview

```python
LanguageModel.from_pretrained(
    model_file,
    *,
    context_length="auto",
    kv_cache_type="auto",
    max_concurrency=1,
    async_init=True,
    load_threads=3,
    prefill_error_threshold=0,
    runtime=None,
)
```

- `model.capabilities` — read-only mapping of backend, dynamic `context_length` / `context_capacity` / `context_usable_tokens`, `kv_cache_type`, `max_concurrency`, `async_init`, `load_threads`, `prefill_error_threshold_default`, and `generation_parameters`.
- `model.count_tokens(messages, *, max_new_tokens=None)` — render and count prompt tokens without inference; returns `fits`, `input_tokens`, `cached_tokens`, `new_prefill_tokens`, `context_capacity`, `context_usable_tokens`, `reserved_output_tokens`.
- `model.generate(messages, *, max_new_tokens=None, do_sample=None, temperature=None, top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None, frequency_penalty=None, seed=None, prefill_error_threshold=None)` — blocking single-turn generation returning `GenerationResult`.
- `model.generate_stream(messages, ...)` — streaming context manager yielding `GenerationUpdate` objects; read `stream.result` after completion or call `stream.close()` to cancel early.
- `model.close()` — release native resources (also called automatically by `with`).

## Parameters

### Loading options

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `model_file` | `str \| PathLike` | required | Path to an encrypted `.pnpu` model file |
| `context_length` | `int \| "auto"` | `"auto"` | Total context capacity (`"auto"` resolves to `8192`; integer `>= 512` up to model `train_ctx`) |
| `kv_cache_type` | `str` | `"auto"` | KV cache precision: `"auto"` (resolves to `"q8_0"`), `"q8_0"`, or `"f16"` |
| `max_concurrency` | `int` | `1` | Maximum concurrent stateless requests (`1..64`) |
| `async_init` | `bool` | `True` | Enable parallel model loading (`load_threads` workers) |
| `load_threads` | `int` | `3` | Number of parallel loading threads when `async_init=True` (`1..16`) |
| `prefill_error_threshold` | `int` | `0` | Default per-request prefill error threshold percentage (`0..99`; `0` disables residual compensation) |
| `runtime` | `Runtime \| None` | `None` | Optional `Runtime(cpu=..., pnpu=...)` instance; see [Runtime API](RUNTIME_API.md) |

### Generation parameters

Omitting or passing `None` uses the unified LM greedy default (`do_sample=False`, `temperature=1.0`, `top_p=1.0`, `top_k=0`, `repetition_penalty=1.0`, `presence_penalty=0.0`, `frequency_penalty=0.0`, `seed=42`, `max_new_tokens=None`, `prefill_error_threshold=0`). Passing `temperature`, `top_p`, or `top_k` without `do_sample=True` raises `InputError`.

| Parameter | Type | Default | Recommended translation preset |
| --- | --- | --- | --- |
| `max_new_tokens` | `int \| None` | `None` (unlimited) | `None` |
| `do_sample` | `bool \| None` | `False` | `True` |
| `temperature` | `float \| None` | `1.0` | `0.7` |
| `top_p` | `float \| None` | `1.0` | `0.6` |
| `top_k` | `int \| None` | `0` | `20` |
| `repetition_penalty` | `float \| None` | `1.0` | `1.05` |
| `presence_penalty` | `float \| None` | `0.0` | `0.0` |
| `frequency_penalty` | `float \| None` | `0.0` | `0.0` |
| `seed` | `int \| None` | `42` | `None` |
| `prefill_error_threshold` | `int \| None` | `0` (`0..99`) | `0` (use `10` or `20` for higher prefill precision) |

Recommended sampling source: upstream [tencent/Hy-MT2-1.8B](https://huggingface.co/tencent/Hy-MT2-1.8B) `generation_config.json` (`temperature=0.7`, `top_p=0.6`, `top_k=20`, `repetition_penalty=1.05`).

## Results and cleanup

### `GenerationResult`

| Field | Type | Meaning |
| --- | --- | --- |
| `text` | `str` | Decoded translation text |
| `finish_reason` | `str` | `"stop"`, `"length"`, or `"cancelled"` |
| `thinking` | `str` | Always `""` for Hy-MT2-1.8B |
| `audio` | `None` | Always `None` for Hy-MT2-1.8B |
| `statistics` | `dict` | Native timing and token counters (`context_tokens`, `new_prefill_tokens`, `cached_tokens`, `generated_tokens`, `lm_ttft_ms`, `decode_tokens_per_second`, `total_native_request_ms`, `prefill_error_threshold`) |

Streaming via `generate_stream(...)` yields `GenerationUpdate(text, delta, finish_reason=None)` objects carrying incremental UTF-8 deltas (`update.is_final` is `True` on the terminal event).

### Errors

All SDK exceptions inherit from `GenerationError` and expose `category`, `native_code`, `operation`, and `code`:

| Exception | When |
| --- | --- |
| `InputError` | Invalid parameter value, invalid message structure, tampered/plaintext model file, or sampling parameters passed without `do_sample=True` |
| `UnsupportedFeatureError` | Unsupported capability requested (multi-turn `assistant`/`tool` roles, multiple `user` messages, `thinking=True`, `return_audio=True`, `past_key_values`, or non-PNPU runtime options) |
| `BusyError` | All `max_concurrency` request slots are busy |
| `ClosedError` | Method called after `model.close()` or `stream.close()` |
| `ResourceError` | Missing model file or insufficient device memory |
| `AuthorizationError` | Aidlux LMS license check failed |
| `BackendError` | PNPU backend initialization or inference failure |
| `InternalError` | Unexpected native runtime failure |

### Lifecycle

Hy-MT2-1.8B is stateless single-turn (`multi_turn=False`, `cross_turn_cache=False`); every call returns Python-owned strings and dicts that remain valid after the model closes. Close streams before closing the model (`stream.close()` cancels an in-flight generation cleanly), and call `model.close()` or use `with LanguageModel.from_pretrained(...) as model:` (`close()` is idempotent):

```python
with LanguageModel.from_pretrained("models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu") as model:
    with model.generate_stream([{"role": "user", "content": prompt}]) as stream:
        for update in stream:
            print(update.delta, end="", flush=True)
            if should_stop():
                stream.close()
                break
```

## Advanced

- **Streaming & early cancellation**: iterate `with model.generate_stream(...) as stream:` and call `stream.close()` to cancel in-flight generation cleanly.
- **Concurrent requests**: pass `max_concurrency=4` to `from_pretrained` and share one `LanguageModel` across threads.
- **Long documents**: split text on 2,000-character natural boundaries and check `model.count_tokens(...)` against `model.capabilities["context_usable_tokens"] // 2`; see [examples/python/long_text_translate.py](../examples/python/long_text_translate.py).
- **Runtime configuration**: customize CPU threads, affinity, or PNPU performance profile via [Runtime API](RUNTIME_API.md).
- **More examples**: see the [examples](../examples/README.md).

### Translation language values

Use Chinese names with the Chinese prompt template when either source or target is Chinese; use English names with the English prompt template otherwise:

| Code | Chinese name | English name |
| --- | --- | --- |
| `zh` | `中文` | `Chinese` |
| `en` | `英语` | `English` |
| `ja` | `日语` | `Japanese` |
| `ko` | `韩语` | `Korean` |
| `fr` | `法语` | `French` |
| `de` | `德语` | `German` |
| `es` | `西班牙语` | `Spanish` |
| `ar` | `阿拉伯语` | `Arabic` |
| `th` | `泰语` | `Thai` |
