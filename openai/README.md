# OpenAI API

Translate text between nine languages on compatible Qualcomm devices from any OpenAI-compatible client.

This server provides a **stateless, single-turn translation API** on port `7863`. It also serves as the inference backend for the dedicated [Web Demo](../README.md#3-run-the-web-demo) on port `51106` (`demo/run.sh` automatically starts it or connects to an existing instance via `--api-base`).

## Quick start

On the device, from the Demo root, after [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model):

```bash
sh openai/start.sh                                  # default: port 7863, max_concurrency=1, --async-init disabled
sh openai/start.sh --max-concurrency 4 --async-init # concurrent translation + faster async load
```

Leave it running. In a second terminal on the device, enter the Demo root, activate the environment and call it with curl:

```bash
cd hy-mt2-1.8b-demo
source .venv/bin/activate
sh openai/examples/curl/translate.sh
```

```json
{"id":"chatcmpl-...","object":"chat.completion","created":1796640519,"model":"Hy-MT2-1.8B","choices":[{"index":0,"message":{"role":"assistant","content":"There will be a meeting at 9:30 am tomorrow. Please arrive at the meeting room ten minutes in advance."},"finish_reason":"stop"}],"usage":{"prompt_tokens":32,"completion_tokens":24,"total_tokens":56,"prompt_tokens_details":{"cached_tokens":1}}}
```

Or with the OpenAI Python client:

```bash
pip install -r openai/requirements.txt
python openai/examples/python/translate_with_chinese.py
```

```text
There will be a meeting at 9:30 am tomorrow. Please arrive at the meeting room ten minutes in advance. After the meeting, we will send the discussion results to all colleagues.
会议明天上午九点半开始。请提前十分钟到达。我们会之后把讨论结果发送给所有同事。
```

## Examples

Each example mirrors the [SDK example](../examples/README.md) of the same name. Run them the same way as `translate_with_chinese.py`:

| Example | What it does |
| --- | --- |
| [python/translate_with_chinese.py](examples/python/translate_with_chinese.py) | Chinese-English and English-Chinese streaming translation using the Chinese instruction template |
| [python/translate_without_chinese.py](examples/python/translate_without_chinese.py) | English-French streaming translation using the English instruction template |
| [python/concurrent_translate.py](examples/python/concurrent_translate.py) | Four concurrent translation requests against a `--max-concurrency 4` server |
| [python/async_init.py](examples/python/async_init.py) | Non-streaming request against a server started with `--async-init` |
| [curl/translate.sh](examples/curl/translate.sh) | Single-turn translation with `curl` |

Prompt templates follow the same rule as the [Python SDK](../README.md#4-python-usage): use the Chinese template with a Chinese `target_language` name (such as `英语`) when either language is Chinese (`translate_with_chinese.py`), and the English template with an English `target_language` name (such as `French`) when translating between non-Chinese languages (`translate_without_chinese.py`). See [Translation language names](../sdk/PYTHON_API.md#translation-language-values) for all supported language names.

The C example (`examples/c/translate.c`) calls the native C ABI directly and has no HTTP counterpart.

## Call it from another machine

Start the server with an API key of your choice in a file:

```bash
sh openai/start.sh --api-key-file <key-file>
```

Copy `run/tls/cert.pem` from the device to the other machine, then run any example there:

```bash
export SSL_CERT_FILE=<path-to>/cert.pem
export OPENAI_BASE_URL=https://<device-ip>:7863/v1
export OPENAI_API_KEY=<your-key>
python openai/examples/python/translate_with_chinese.py
```

You can also connect the Web Demo to a running OpenAI API server with `--api-base` (and optional `--api-key` / `--ca-cert`):

```bash
bash demo/run.sh --api-base http://127.0.0.1:7863 --port 51106
```

## Limits

- **Context length**: 8,192 total tokens (8,160 usable tokens including prompt and output). Inputs exceeding the usable budget are rejected.
- **Stateless single-turn only**: Each request is independent (`POST /v1/chat/completions` and `POST /v1/responses` with `store: false`). Multi-turn history (`assistant`/`tool` messages, multiple `user` messages), `store: true`, `conversation`, `previous_response_id`, and `truncation: "auto"` are rejected with HTTP `400`.
- **Trimmed endpoints**: `/v1/conversations*`, `/v1/edge_extension/conversations*`, `/v1/files*`, `GET/DELETE /v1/responses/{id}*`, `/v1/edge_extension/apply-template`, and the generic Web UI (`/`) are disabled and return HTTP `404`.
- **Concurrency and initialization**: Defaults to `--max-concurrency 1` and `--async-init` disabled (synchronous load). Pass `--max-concurrency K` (e.g. `4`) for concurrent translation requests and `--async-init` for faster multi-shard initialization.

See [HTTP_API.md](HTTP_API.md) for every endpoint, field and error.
