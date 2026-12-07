# Web Demo

Follow [Install](../README.md#install) for device prerequisites, the LMS precheck and Demo installation; then [download one model target](../docs/MODEL_SETUP.md). From the repository root, keep that same `.venv` activated (`source .venv/bin/activate`):

```bash
bash demo/run.sh --models models --port 51106
```

By default, `demo/run.sh` starts the local OpenAI-compatible API server (`openai/serve.py` on `127.0.0.1:7863`) and connects the Web Demo to it, stopping both cleanly on exit (`Ctrl+C`). If a local OpenAI API server is already running (for example via `sh openai/start.sh`), `demo/run.sh` reuses it automatically or connects to a custom endpoint with `--api-base`:

```bash
bash demo/run.sh --api-base http://127.0.0.1:7863 --port 51106
bash demo/run.sh --api-base https://<device-ip>:7863/v1 --api-key <key> --ca-cert run/tls/cert.pem --port 51106
```

Open `http://<device-ip>:51106`, replacing `<device-ip>` with the IP address of the device running the Demo. Select source/target languages, edit text, and select **Translate**. Output streams over SSE; **Stop** cancels the active request and retains incomplete output. Copy/download exports completed or explicitly marked incomplete text. Short mode accepts up to 2,000 characters; long mode accepts up to 20,000 characters and splits the document into independent segments. Every request and segment is independent, without conversation memory or cross-turn KV cache.

Language selection, translation instructions, document segmentation, HTTP jobs and UI state belong to the Web Demo layer (`demo/server.py`, `demo/translation.py`, `demo/long_text.py`). Both short and long translation use Chinese instructions with Chinese target-language names when the source or target is `zh`; other directions use English instructions and English language names. Inference runs through the OpenAI-compatible HTTP API (`POST /v1/responses` streaming SSE, `GET /v1/models`, `GET /health`) rather than loading `LanguageModel` directly in the Web Demo process.

The Web Demo serves one translation job at a time. Busy requests are rejected. Stop/disconnect cancels the active stream; completion is only reported after a terminal event. If the API backend becomes unavailable, use **Reload model** to reconnect once the API server is healthy. Shutdown stops admission, cancels and joins in-flight jobs, closes the API client, and stops any auto-started local API server.

`--host` defaults to `0.0.0.0`; `--port` defaults to `51106`; `--timeout` defaults to `120` seconds per segment (long requests also have a `600` second total deadline); `--api-base` defaults to `http://127.0.0.1:7863`. No authentication/TLS is provided on the Web Demo port itself; use a trusted LAN.

## Languages

Choose two different language codes. Source and target are both required; `auto` is unavailable in the Demo selection.

| Code | Language |
| --- | --- |
| zh | Chinese |
| en | English |
| ja | Japanese |
| ko | Korean |
| fr | French |
| de | German |
| es | Spanish |
| ar | Arabic |
| th | Thai |

The underlying model accepts text messages and translation instructions; this language selector belongs to the Web Demo. Translations can contain errors in names, facts or intent; review output for your use.

## Generation preset

The Web Demo explicitly sends this Demo's recommended translation sampling preset (`temperature=0.7`, `top_p=0.6`, `top_k=20`, `repetition_penalty=1.05`) on every `POST /v1/responses` request, with `store=false` and `stream=true`.
