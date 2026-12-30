# Web Demo

Follow [Install](../README.md#install) for device prerequisites, the LMS precheck and Demo installation; then [download the `.pnpu` model](../docs/MODEL_SETUP.md). From the repository root, keep that same `.venv` activated (`source .venv/bin/activate`):

```bash
bash demo/run.sh --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu --port 51106
```

`demo/run.sh` loads `pandora_hy_mt2_1_8b.LanguageModel` directly in-process in `demo/server.py` (no external HTTP inference server required). Open `http://<device-ip>:51106`, replacing `<device-ip>` with the IP address of the device running the Demo. Select source/target languages, edit text, and select **Translate**. Output streams over SSE; **Stop** cancels the active request and retains incomplete output.

Short mode accepts up to 2,000 characters; long mode accepts up to 20,000 characters and automatically splits the document on 2,000-character natural paragraph/sentence boundaries with dynamic token-budget validation (`context_usable_tokens // 2` via `model.count_tokens()`). Every request and segment is stateless and independent.

`--host` defaults to `0.0.0.0`; `--port` defaults to `51106`; `--timeout` defaults to `120` seconds per segment (long requests have a `600` second total deadline); `--context-length` defaults to `auto` (`8192`); `--kv-cache-type` defaults to `auto` (`q8_0`); `--load-threads` defaults to `3`. Stop with `Ctrl+C`. Use a trusted LAN.

## Languages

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

## Generation preset

The Web Demo explicitly passes this Demo's recommended translation sampling preset (`do_sample=True`, `temperature=0.7`, `top_p=0.6`, `top_k=20`, `repetition_penalty=1.05`) on every `LanguageModel.generate_stream()` call.
