"""Load Hy-MT2-1.8B with async_init=True to accelerate multi-shard initialization."""
from pathlib import Path
import time

from pandora_hy_mt2_1_8b import LanguageModel

MODEL_DIR = Path("models")
if not (MODEL_DIR / "models.json").is_file():
    MODEL_DIR = MODEL_DIR / "hy-mt2"

prompt = (
    "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n"
    "会议明天上午九点半开始，请提前十分钟到达。"
)

t0 = time.monotonic()
with LanguageModel.from_pretrained(MODEL_DIR, async_init=True) as model:
    load_ms = (time.monotonic() - t0) * 1000.0
    print(f"Loaded with async_init={model.capabilities['async_init']} in {load_ms:.1f} ms")
    result = model.generate(
        [{"role": "user", "content": prompt}],
        do_sample=True,
        temperature=0.7,
        top_p=0.6,
        top_k=20,
        repetition_penalty=1.05,
    )
    print(result.text)
