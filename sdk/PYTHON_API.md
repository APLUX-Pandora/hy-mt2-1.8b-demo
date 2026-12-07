# Python API

`pandora_hy_mt2_1_8b` loads local Hy-MT2-1.8B models for stateless single-turn text translation.

## Quick start

Complete [SDK installation](README.md) and [model preparation](../docs/MODEL_SETUP.md). From the Demo repository root, activate the same environment with `source .venv/bin/activate`.

**Chinese-related translation — use this template when either language is Chinese.**
Fill `target_language` with a Chinese name from the language table, such as `英语`.

The SDK defaults to greedy decoding (`do_sample=False`) with `max_new_tokens=None` (bounded by EOS or the remaining usable context out of 8,160 tokens). The examples explicitly pass this Demo's recommended translation sampling preset. Pass `max_concurrency=K` for concurrent requests and `async_init=True` for faster multi-shard loading.

```python
from pandora_hy_mt2_1_8b import LanguageModel

target_language = "英语"
source_text = "会议明天上午九点半开始，请提前十分钟到达。"
prompt = (
    f"将以下文本翻译为{target_language}，"
    f"注意只需要输出翻译后的结果，不要额外解释：\n\n{source_text}"
)
messages = [{"role": "user", "content": prompt}]

with LanguageModel.from_pretrained("models") as model:
    result = model.generate(
        messages,
        do_sample=True,
        temperature=0.7,
        top_p=0.6,
        top_k=20,
        repetition_penalty=1.05,
    )
    print(result.text)
```

**Translation between non-Chinese languages — use the English template.**
Fill `target_language` with an English name from the language table, such as `French`.
Use the same activated environment.

```python
from pandora_hy_mt2_1_8b import LanguageModel

target_language = "French"
source_text = "The meeting starts at nine thirty tomorrow morning. Please arrive ten minutes early."
prompt = (
    f"Translate the following text into {target_language}. "
    "Note that you should only output the translated result "
    f"without any additional explanation:\n\n{source_text}"
)
messages = [{"role": "user", "content": prompt}]

with LanguageModel.from_pretrained("models") as model:
    result = model.generate(
        messages,
        do_sample=True,
        temperature=0.7,
        top_p=0.6,
        top_k=20,
        repetition_penalty=1.05,
    )
    print(result.text)
```

[Nine language values](#translation-language-values). Language codes identify the pair; put the corresponding full name into the translation instruction.

Each call uses only its supplied input. Translation can contain errors in names, facts or sentence intent; review the result for your use.

## API overview

| Entry / signature | Purpose | Return | Example |
| --- | --- | --- | --- |
| `LanguageModel.from_pretrained(model_dir, *, runtime=None, max_concurrency=1, async_init=False)` | Load one local model package; also available as `LanguageModel(...)` | Owned `LanguageModel` | [Chinese-related translation](../examples/python/translate_with_chinese.py) |
| `model.generate(messages, *, max_new_tokens=None, do_sample=None, temperature=None, top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None, frequency_penalty=None, seed=None, thinking=False, return_audio=False, past_key_values=None)` | Generate text to completion | `GenerationResult` | Quick start |
| `model.generate_stream(messages, *, max_new_tokens=None, do_sample=None, temperature=None, top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None, frequency_penalty=None, seed=None, thinking=False, return_audio=False, past_key_values=None)` | Create an owned text stream; iterate to receive incremental updates | `GenerationStream` iterator/context manager | Streaming below |
| `model.count_tokens(messages, *, thinking=False, return_audio=False, past_key_values=None, max_new_tokens=None)` | Count rendered prompt tokens against the live usable context budget (8,160 of 8,192) | Read-only dict | Context budget check |
| `model.capabilities` | Read supported inputs, outputs, context limits, concurrency and generation controls | Read-only mapping (`MappingProxyType`) | `print(dict(model.capabilities))` after loading |
| `model.max_concurrency` | Read the configured concurrent request limit for this model instance | `int` | `print(model.max_concurrency)` |
| `model.close()` | Close an idle model; also called by model context-manager exit | `None` | Quick start |
| `iter(stream)` / `next(stream)` | Receive Unicode updates, including one terminal update | `GenerationUpdate`; then `StopIteration` | Streaming below |
| `stream.result` | Read the final result after completion or cancellation of a started stream | `GenerationResult` | Streaming below |
| `stream.close()` | Cancel started work if necessary, join it and release the request slot; context-manager exit does the same | `None` | Early exit below |

Unknown keyword arguments raise `TypeError`. Passing a non-`None` `past_key_values`, `thinking=True`, or `return_audio=True` raises `UnsupportedFeatureError`. No `DynamicCache` or cross-turn cache class is exported; every translation request is stateless (`model.capabilities["multi_turn"] == False`, `model.capabilities["cross_turn_cache"] == False`).

## Parameters

### Loading

| Parameter | Type | Required / default | Values and restrictions | Unit |
| --- | --- | --- | --- | --- |
| `model_dir` | str, path-like or None | Required argument; `None` reads `HY_MT2_MODELS` | Explicit package root containing `models.json`, shared files and a complete target for the host SoC. `None` fails when `HY_MT2_MODELS` is unset. Empty/NUL paths fail. | Path |
| `runtime` | this SDK's `Runtime` or None | Optional; `None` | `None` uses CPU default, burst, normal and device 0. An external `Runtime` is borrowed and must outlive its models. | None |
| `max_concurrency` | int | Optional; `1` | Positive integer (`<= 0` or non-int raises `InputError`). Enables multi-threaded concurrent single-turn requests on one model instance; excess requests queue in FIFO order or raise `BusyError` when slots are exhausted. On 32-bit DSP PD platforms, `hot_slots=1` keeps one active KV slot on DSP PD and swaps inactive slots in CPU DDR (platforms with >4 GB DSP PD virtual address space such as IQ10 may use `hot_slots=max_concurrency`). | Requests |
| `async_init` | bool | Optional; `False` | Boolean only (non-bool raises `InputError`). When `True`, enables asynchronous multi-shard initialization for faster loading; automatically falls back to synchronous initialization where unsupported. | None |

See [Runtime](RUNTIME_API.md) for hardware configuration and [model setup](../docs/MODEL_SETUP.md) for target names.

### Messages: both generation functions

| Parameter / field | Type | Required / default | Values and restrictions | Unit |
| --- | --- | --- | --- | --- |
| `messages` | list or tuple of dict | Required | Exactly one `user` message, optionally preceded by one `system` message. No `assistant`/`tool` history, multiple `user` turns or non-text media. | Ordered messages |
| `role` | str | Required per message | `system`: optional first instruction; `user`: final translation request. Neither `None` nor `auto` is supported. | None |
| `content` | str or list of text dict | Required per message | Nonblank UTF-8 text without NUL or model control markers. Text-list entries are concatenated in order without inserted separators. | Text |
| text-entry `type` | str | Required in a content list | `text` only | None |
| text-entry `text` | str | Required in a content list | Same content restrictions | Text |

Messages accept only single-turn `user` (plus optional leading `system`) text content; `assistant` or `tool` roles, unknown roles, non-text content entries and multiple `user` turns are rejected with `UnsupportedFeatureError`. Missing/empty messages, malformed entries, NUL bytes or model control markers raise `InputError`. The configured model context has 8,192 total positions (`8,160` usable tokens including BOS, prompt template and generated output). Use `model.count_tokens(messages)` to inspect exact token usage before generation. Prompts exceeding the usable context raise `InputError` (`code == "context_length_exceeded"`) without truncation. The effective output limit is the smaller of `max_new_tokens` (when provided) and the remaining usable context.

There is no SDK language enum or source/target argument: specify the target language in the user instruction. The [Web Demo](../demo/README.md) provides its own nine-language selection; it does not change the SDK signature. No system prompt is inserted automatically. Chinese-related directions use a Chinese translation instruction and Chinese language names; other directions use an English instruction and English language names. The two complete [translation examples](../examples/README.md) show both cases. Pass the instruction as user content; the SDK adds the HY chat delimiters, so do not insert model control tokens yourself.

### Translation language values

This Demo provides nine translation languages. The following values fill `target_language`
in the Usage templates and example scripts. Choose different source and target languages.
If either language is `zh`, use the Chinese template and the Chinese-template value;
otherwise use the English template and the English-template value. These full names are
instruction text, not an additional SDK enum or `language` keyword. Do not substitute the
short code for the full name. No `None` or `auto` language selection is provided.

| Code | Chinese-template value | English-template value |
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

### Generation: shared by generate and generate_stream

| Parameter | Type | Required / omitted or None resolution | Legal values and restrictions | Unit |
| --- | --- | --- | --- | --- |
| `max_new_tokens` | int or None | Optional; **None** (remaining context) | 1..2147483647; upper bound on new output tokens, capped by remaining usable context (`8,160 - input_tokens`). | Output tokens |
| `do_sample` | bool or None | Optional; **None** (defaults to `False`, greedy) | `False` selects greedy decoding. `True` enables sampling. Non-bool raises `InputError`. | None |
| `temperature` | int/float or None | Optional; **None** (sampling only) | Positive finite value, bool rejected; requires `do_sample=True` (otherwise `InputError`). | Dimensionless |
| `top_p` | int/float or None | Optional; **None** (sampling only) | Finite `(0, 1]`; `1` disables nucleus filtering; bool rejected; requires `do_sample=True` (otherwise `InputError`). | Probability mass |
| `top_k` | int or None | Optional; **None** (sampling only) | `0` disables filtering; `2..2147483647` selects candidates; `1` raises `InputError` (use `do_sample=False` for greedy); requires `do_sample=True`. | Candidate count |
| `repetition_penalty` | int/float or None | Optional; **None** (disabled) | Positive finite value; `1.0` disables penalty. | Dimensionless |
| `presence_penalty` | int/float or None | Optional; **None** (disabled) | Finite value in `[-2.0, 2.0]`; `0.0` disables penalty. | Dimensionless |
| `frequency_penalty` | int/float or None | Optional; **None** (disabled) | Finite value in `[-2.0, 2.0]`; `0.0` disables penalty. | Dimensionless |
| `seed` | int or None | Optional; **None** (default `42`) | Integer for reproducible sampling; bool rejected. | None |
| `thinking` | bool | Optional; **False** | `False` only. `True` raises `UnsupportedFeatureError`; non-bool raises `InputError`. | None |
| `return_audio` | bool | Optional; **False** | `False` only. `True` raises `UnsupportedFeatureError`; non-bool raises `InputError`. | None |
| `past_key_values` | None | Optional; **None** | `None` only. Any non-`None` value raises `UnsupportedFeatureError`. | None |

Omitted values and `None` use the SDK's unified greedy defaults on every request (`do_sample=False`, `seed=42`, `max_new_tokens=None`, penalties disabled). Passing explicit `temperature`, `top_p`, or `top_k` requires `do_sample=True`; otherwise `InputError` is raised. The Demo and examples explicitly pass the recommended translation sampling preset (`do_sample=True`, `temperature=0.7`, `top_p=0.6`, `top_k=20`, `repetition_penalty=1.05`). The model package defines BOS, EOS, template, prefix, context and RoPE.

## Results and cleanup

| Object / field | Type / values | Meaning |
| --- | --- | --- |
| `GenerationResult.text` | str | Newly generated text |
| `GenerationResult.thinking` | str | Always `""` (thinking mode is not supported) |
| `GenerationResult.audio` | None | Text-only output |
| `GenerationResult.finish_reason` | `stop`, `length` or `cancelled` | Normal completion, reaching the effective output limit, or confirmed cancellation; backend/context failures raise errors rather than report success |
| `GenerationResult.statistics` | `MappingProxyType` or None | Token counts and latency metrics when available |
| `GenerationResult.is_complete` | bool | `True` only for `stop` |
| `GenerationUpdate.delta` | str | New Unicode text since the previous update; terminal delta can be empty |
| `GenerationUpdate.text` | str | Accumulated text |
| `GenerationUpdate.finish_reason` | None, `stop`, `length` or `cancelled` | `None` while running; one terminal update ends iteration |
| `GenerationUpdate.thinking_delta` | str | Always `""` |
| `GenerationUpdate.audio_delta` | None | Text-only output |
| `GenerationUpdate.is_final` | bool | Whether `finish_reason` is present |

### Errors

| Exception | Meaning / action |
| --- | --- |
| `GenerationError` | Common base; exposes `category`, `native_code`, `operation` and `code`, with Python exception chaining for causes |
| `InputError` | Invalid input, encoding, conflicting parameter or context budget exceeded (`code == "context_length_exceeded"`); correct input and retry |
| `UnsupportedFeatureError` | Requested capability, role, modality or option (such as multi-turn, `past_key_values`, `thinking=True`, `return_audio=True`) is unavailable |
| `BusyError` | Concurrency slots exhausted, stream already being iterated, active streams open during `model.close()`, or `stream.result` not yet final |
| `ClosedError` | Model or stream is closed, or inherited across `fork` |
| `ResourceError` | Missing or invalid model package, unsupported host SoC target, or allocation failure |
| `AuthorizationError` | Protected model package authorization failed |
| `BackendError` | Underlying inference runtime or NPU backend failure; close the model and recreate it after resolving the cause |
| `InferenceError` | Backwards-compatible subclass of `BackendError` (also raised when reading `stream.result` after a failed stream) |
| `InternalError` | Unexpected internal error |
| `RuntimeNativeError` | Runtime native failure with `code` (a `PANDORA_RUNTIME_ERROR_*` value); see Runtime reference |

These classes are exported from `pandora_hy_mt2_1_8b`. Models, streams and `Runtime` objects are process-local; do not inherit live objects through `fork`, use `spawn`/`exec`.

### Lifecycle

Reaching the effective output limit successfully returns `length`. Read `stream.result` after consuming the terminal update or closing a started stream. Closing requests cancellation if work is still in progress and waits for the native worker to finish. The result retains the text received through the actual terminal state, including a normal result that was already available at close. If inference fails during close, `stream.result` raises `InferenceError`. Cached results remain readable after close.

```python
with model.generate_stream(
    messages,
    do_sample=True,
    temperature=0.7,
    top_p=0.6,
    top_k=20,
    repetition_penalty=1.05,
) as stream:
    for update in stream:
        print(update.delta, end="", flush=True)
    result = stream.result
```

For early exit:

```python
with model.generate_stream(
    messages,
    do_sample=True,
    temperature=0.7,
    top_p=0.6,
    top_k=20,
    repetition_penalty=1.05,
) as stream:
    for update in stream:
        print(update.delta, end="", flush=True)
        if len(update.text) >= 40:
            break
# A started stream has stopped before this point.
result = stream.result
```

Both fragments assume an already loaded model and `messages` prepared as above. Always close completed streams before closing the model. One `LanguageModel` instance supports up to `max_concurrency` concurrent `generate` / `generate_stream` requests across threads (with interleaved streaming and isolated per-stream cancellation and error handling); each individual `GenerationStream` must be iterated and closed without concurrent `next()` / `close()` on the same stream. `model.close()` raises `BusyError` while any stream is still open. Close streams, then models, then caller-owned `Runtime`. `close()` is idempotent after success; a native teardown error is not successful release or permission to reuse the model.

`model.capabilities` returns a read-only mapping (`MappingProxyType`) with keys: `model_id`, `target`, `inputs` (`("text",)`), `outputs` (`("text",)`), `streaming` (`True`), `multi_turn` (`False`), `cross_turn_cache` (`False`), `cache_seed_history` (`False`), `cache_snapshot` (`False`), `cache_rebuild` (`False`), `cache_reset` (`False`), `cache_query` (`False`), `cache_turn_rollback` (`False`), `cache_output_mode_bound` (`False`), `thinking` (`False`), `default_system_prompt`, `token_count` (`True`), `generation_statistics` (`True`), `context_capacity` (`8192`), `context_usable_tokens` (`8160`), `generation_parameters` (tuple of supported generation control names), `max_concurrency` (`int`), `async_init` (`bool`), `tools` (`False`) and `response_format` (`("text",)`).

## Advanced

[Runtime](RUNTIME_API.md) documents `CpuOptions`, `QnnOptions` and status queries. [Examples](../examples/README.md) lists all runnable Python/C entry points, including concurrent streaming (`concurrent_translate.py`) and accelerated multi-shard initialization (`async_init.py`). [C ABI](../docs/C_ABI.md) documents native integration. Internal underscore modules, Web helpers and diagnostics are outside the public model SDK API.
