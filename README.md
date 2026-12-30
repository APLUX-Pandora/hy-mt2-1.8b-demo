# Hy-MT2-1.8B

<p align="center">
  <a href="https://huggingface.co/APLUX-Pandora/Hy-MT2-1.8B"><img src="https://img.shields.io/badge/Hugging%20Face-HY--MT2--1.8B-E3B800?style=for-the-badge&amp;logo=huggingface&amp;logoColor=FFD21E&amp;labelColor=555555" alt="Hugging Face: Hy-MT2-1.8B"></a>
  <a href="https://github.com/APLUX-Pandora/hy-mt2-1.8b-demo"><img src="https://img.shields.io/badge/GitHub-HY--MT2--1.8B-000000?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;labelColor=555555" alt="GitHub: Hy-MT2-1.8B"></a>
</p>

Translate short text and long documents between nine languages on compatible Qualcomm devices with the PNPU backend. Each translation request is stateless and independent.

Based on [Hy-MT2-1.8B](https://huggingface.co/tencent/Hy-MT2-1.8B).

**Demo recording:** reserved for a post-release recording.

<a id="install"></a>
## 1. Install

Clone the Demo and enter its root directory:

```bash
git clone https://github.com/APLUX-Pandora/hy-mt2-1.8b-demo.git
cd hy-mt2-1.8b-demo
```

### Prepare the device

Use a compatible Linux device with Aidlux LMS and the required drivers, DSP firmware and BSP/FastRPC support. The SDK includes its PNPU runtime and Hexagon HTP DSP skels.

Check the activation:

```bash
sudo lms check
```

Continue only when it returns true.

See [device prerequisites](sdk/environment.md) for required system libraries.

### Install the Demo and SDK

Use Python 3.10–3.12. Create and activate the Demo environment, then install:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

This installs the SDK, the Web Demo and the Hugging Face CLI. To use only the SDK in your own application, see the [SDK installation](sdk/README.md#install).

The checkout includes the prebuilt native library, DSP skels, and bundled Runtime wheel. SDK installation verifies the native library and DSP skels, and the SDK checks the native library version and Runtime ABI when loading the model.

<a id="download-one-target"></a>
## 2. Get the model

A single encrypted `.pnpu` model file works across all supported devices. For a private model, run `hf auth login` first.

Download `HY-MT2-1.8B-Q4_K_M.pnpu`:

```bash
hf download APLUX-Pandora/Hy-MT2-1.8B --local-dir models --include "targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu"
```

See [Model setup](docs/MODEL_SETUP.md) for supported SoCs and available `.pnpu` variants.

<a id="use"></a>
## 3. Run the Web Demo

```bash
bash demo/run.sh --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu --port 51106
```

Open `http://<device-ip>:51106/`, choose languages, enter text and select **Translate**. Supports short text and segmented long-document translation (up to 20,000 characters, automatically split on 2,000-character natural boundaries and dynamic context budget). Stop it with `Ctrl+C`. Use a trusted LAN. See the [Web Demo guide](demo/README.md).

## 4. Python Usage

Omitting sampling parameters defaults to greedy decoding (`do_sample=False`, `max_new_tokens=None`). Recommended sampling profile (from `models.json`):

| Mode | `do_sample` | `temperature` | `top_p` | `top_k` | `repetition_penalty` |
| --- | --- | --- | --- | --- | --- |
| Translation | `True` | `0.7` | `0.6` | `20` | `1.05` |

**Chinese-related translation — use this template when either language is Chinese.**
Fill `target_language` with a Chinese name from the [language table](sdk/PYTHON_API.md#translation-language-values), such as `英语`.

```python
from pandora_hy_mt2_1_8b import LanguageModel

target_language = "英语"
source_text = "会议明天上午九点半开始，请提前十分钟到达。"
prompt = (
    f"将以下文本翻译为{target_language}，"
    f"注意只需要输出翻译后的结果，不要额外解释：\n\n{source_text}"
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

**Translation between non-Chinese languages — use this English template.**
Fill `target_language` with an English name from the [language table](sdk/PYTHON_API.md#translation-language-values), such as `French`.

```python
from pandora_hy_mt2_1_8b import LanguageModel

target_language = "French"
source_text = "The meeting starts at nine thirty tomorrow morning. Please arrive ten minutes early."
prompt = (
    f"Translate the following text into {target_language}. "
    "Note that you should only output the translated result "
    f"without any additional explanation:\n\n{source_text}"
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

See the [Python API](sdk/PYTHON_API.md), [Runtime API](sdk/RUNTIME_API.md) and [Examples](examples/README.md).

## Documentation

- [Model setup](docs/MODEL_SETUP.md)
- [SDK overview](sdk/README.md)
- [Python API](sdk/PYTHON_API.md)
- [Runtime API](sdk/RUNTIME_API.md)
- [C ABI](docs/C_ABI.md)
- [Examples](examples/README.md)
- [Web Demo](demo/README.md)
- [Licensing](LICENSING.md)

## License

See [LICENSING.md](LICENSING.md), [NOTICE](NOTICE) and [LICENSES](LICENSES/).
