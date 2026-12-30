# Hy-MT2-1.8B SDK

Load a local encrypted Hy-MT2-1.8B `.pnpu` model and translate text from Python or C.

## What's included

The Python package path is relative to the installed environment. `SHA256SUMS` covers the bundled native library, DSP skels, and shared Runtime interfaces.

| Path | Content |
| --- | --- |
| `pandora_hy_mt2_1_8b/` | Python package (`from pandora_hy_mt2_1_8b import LanguageModel`) |
| `include/` | C headers (`hy_mt2.h`, `pandora_runtime.h`) |
| `lib/` | Prebuilt native library (`libhy_mt2.so`) and `lib/pnpu/` DSP skels |
| `SHA256SUMS` | Checksums of the shipped files |

## Install

In your application's activated Python 3.10–3.12 environment, from the Demo root:

```bash
python -m pip install sdk/wheels/pandora_runtime-*.whl
python -m pip install ./sdk
```

The device must pass `sudo lms check`. The SDK does not install LMS or drivers and does not download models; see [Get the model](../README.md#2-get-the-model).

## Usage

Omitting sampling parameters defaults to greedy decoding (`do_sample=False`, `max_new_tokens=None`). Recommended sampling profile (from `models.json`):

| Mode | `do_sample` | `temperature` | `top_p` | `top_k` | `repetition_penalty` |
| --- | --- | --- | --- | --- | --- |
| Translation | `True` | `0.7` | `0.6` | `20` | `1.05` |

**Chinese-related translation — use this template when either language is Chinese.**
Fill `target_language` with a Chinese name from the [language table](PYTHON_API.md#translation-language-values), such as `英语`.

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
Fill `target_language` with an English name from the [language table](PYTHON_API.md#translation-language-values), such as `French`.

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

## Documentation

- [Python API](PYTHON_API.md)
- [C ABI](../docs/C_ABI.md)
- [Examples](../examples/README.md)
- [Runtime](RUNTIME_API.md)
- [Python package](PYTHON_PACKAGE.md)
- [Licensing](../LICENSING.md)
