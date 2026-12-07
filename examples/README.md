# Examples

## Overview

| Example | What it shows |
| --- | --- |
| [python/translate_with_chinese.py](python/translate_with_chinese.py) | Chinese-English and English-Chinese streaming translation using the Chinese instruction template |
| [python/translate_without_chinese.py](python/translate_without_chinese.py) | English-French streaming translation using the English instruction template |
| [python/concurrent_translate.py](python/concurrent_translate.py) | Four concurrent streaming translations on a single `LanguageModel(..., max_concurrency=4)` instance |
| [python/async_init.py](python/async_init.py) | Accelerated multi-shard loading with `async_init=True` |
| [c/translate.c](c/translate.c) | Opening a model and streaming a translation through the C ABI |

For HTTP / OpenAI client examples, see [openai/README.md](../openai/README.md).

## Before you run

Complete [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model). Run every command from the Demo root in the activated environment. Stop the Web Demo first; examples and the Web Demo share the NPU.

## Python examples

### translate_with_chinese.py

Chinese-English and English-Chinese streaming translation using the Chinese instruction template.

```bash
python examples/python/translate_with_chinese.py
```

Output:

```text
There will be a meeting at 9:30 am tomorrow. Please arrive at the meeting room ten minutes in advance. After the meeting, we will send the discussion results to all colleagues.
会议明天上午九点半开始。请提前十分钟到达。我们会之后把讨论结果发送给所有同事。
```

### translate_without_chinese.py

English-French streaming translation using the English instruction template.

```bash
python examples/python/translate_without_chinese.py
```

Output:

```text
La réunion commence à neuf heures trente demain matin. Veuillez arriver dix minutes en avance. Nous transmettrons les résultats de la discussion à tous les collègues plus tard.
```

### concurrent_translate.py

Four concurrent streaming translations on a single `LanguageModel(..., max_concurrency=4)` instance.

```bash
python examples/python/concurrent_translate.py
```

Output:

```text
[en->zh] 边缘NPU同时处理多个翻译请求。
[en->fr] Bonjour à tous. Commençons la revue.
[zh->en] There will be a meeting at 9:30 am tomorrow. Please arrive at the meeting room ten minutes in advance.
[zh->ja] 本日の発表会にご参加いただき、ありがとうございます。エンドサイド翻訳モデルをご体験いただけます。
```

### async_init.py

Accelerated multi-shard loading with `async_init=True`.

```bash
python examples/python/async_init.py
```

Output:

```text
The meeting will start at 9:30 am tomorrow. Please arrive ten minutes in advance.
```

## C example

### translate.c

Demonstrates opening the model with `hy_mt2_model_open`, streaming a translation via `hy_mt2_stream_start_json` / `hy_mt2_stream_next_json`, and releasing resources cleanly.

Build against the headers and prebuilt library in `sdk/`:

```bash
runtime_dir=$(python -c "import pathlib,pandora_runtime; print(pathlib.Path(pandora_runtime.__file__).parent)")
cc -std=c99 -Wall -Wextra -Werror -I sdk/include examples/c/translate.c -L sdk/lib -L"$runtime_dir" -Wl,--no-as-needed -l:libpandora_runtime.so.5 -Wl,--as-needed -Wl,-rpath,"$runtime_dir" -lhy_mt2 -Wl,-rpath,'$ORIGIN/../../sdk/lib' -o examples/c/translate
examples/c/translate models
```

Output:

```text
{"final":true,"text":"早上好。","thinking":"","finish_reason":"stop",...}
```

See [C ABI](../docs/C_ABI.md) for ownership and error handling.
