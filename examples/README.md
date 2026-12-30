# Examples

Runnable Python examples for the Hy-MT2-1.8B pure-PNPU SDK. Every example explicitly passes the Demo's recommended translation sampling preset (`do_sample=True`, `temperature=0.7`, `top_p=0.6`, `top_k=20`, `repetition_penalty=1.05`).

## Overview

| Example | Language | What it shows |
| --- | --- | --- |
| [translate_with_chinese.py](python/translate_with_chinese.py) | Python | Chinese-related translation (`zh -> en`) with Chinese prompt template |
| [translate_without_chinese.py](python/translate_without_chinese.py) | Python | Non-Chinese translation (`en -> fr`) with English prompt template |
| [concurrent_translate.py](python/concurrent_translate.py) | Python | 4-way concurrent stateless streaming with single-stream cancellation isolation |
| [async_init.py](python/async_init.py) | Python | Parallel loading (`async_init=True`, `load_threads=3`) vs single-threaded loading |
| [long_text_translate.py](python/long_text_translate.py) | Python | Long-document (>2,000 chars) natural-boundary + dynamic token-budget segmented translation |

## Before you run

Complete [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model). Run every command from the Demo root in the activated environment. Stop the Web Demo first; examples and the Web Demo share the NPU.

## Python examples

### 1. Chinese-related translation

```bash
python examples/python/translate_with_chinese.py --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu
```

Sample output:

```text
The meeting starts at 9:30 am tomorrow. Please arrive ten minutes in advance.
finish_reason=stop stats={'cached_tokens': 0, 'context_tokens': 32, 'decode_ms': 473.46, 'decode_tokens_per_second': 35.91, 'generated_tokens': 18, 'lm_ttft_ms': 50.31, 'new_prefill_tokens': 32, 'prefill_error_threshold': 0, 'prefill_ms': 49.08, 'prefill_tokens_per_second': 651.98, 'prompt_tokens': 32, 'total_native_request_ms': 523.77}
```

### 2. Non-Chinese translation

```bash
python examples/python/translate_without_chinese.py --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu
```

Sample output:

```text
La réunion commence à neuf heures trente demain matin. Veuillez arriver dix minutes en avance.
finish_reason=stop stats={'cached_tokens': 0, 'context_tokens': 39, 'decode_ms': 762.80, 'decode_tokens_per_second': 36.71, 'generated_tokens': 29, 'lm_ttft_ms': 53.97, 'new_prefill_tokens': 39, 'prefill_error_threshold': 0, 'prefill_ms': 52.80, 'prefill_tokens_per_second': 738.68, 'prompt_tokens': 39, 'total_native_request_ms': 816.77}
```

### 3. Concurrent stateless translation

```bash
python examples/python/concurrent_translate.py --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu --max-concurrency 4
```

Sample output:

```text
[0] finish_reason=stop: Today, the weather is clear, making it suitable for a walk outside.
[1] finish_reason=cancelled: 金曜
[2] finish_reason=stop: Le train part de la plateforme quatre à midi.
[3] finish_reason=stop: Bitte überprüfen Sie die Sensordaten vor dem Beginn des Tests.
```

### 4. Parallel initialization

```bash
python examples/python/async_init.py --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu --load-threads 3
```

Sample output:

```text
async_init=True  (load_threads=3): 1466.8 ms -> The end-side acceleration engine supports parallel loading to reduce the cold start time.
async_init=False (load_threads=1): 2126.8 ms -> The end-side acceleration engine supports parallel loading to reduce the cold start time.
```

### 5. Long-document segmented translation

```bash
python examples/python/long_text_translate.py --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu
```

Sample output:

```text
Document length: 2743 chars -> 2 segments (context_usable_tokens=8190)
Segment 1/2: chars=1830 finish_reason=stop generated_tokens=125
Segment 2/2: chars=913 finish_reason=stop generated_tokens=124

--- Translated preview (first 400 chars) ---
The deployment of on-device large language models faces multiple constraints related to computing power, memory bandwidth, and power consumption. By compiling the model weights and computation graphs offline into encrypted instruction representations suitable for specialized neural network processors, applications can reliably perform multilingual document translation and real-time streaming outpu
```
