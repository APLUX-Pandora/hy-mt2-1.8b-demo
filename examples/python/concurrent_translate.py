"""Concurrent multi-thread streaming translation with a single Hy-MT2-1.8B instance."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading

from pandora_hy_mt2_1_8b import LanguageModel

MODEL_DIR = Path("models")
if not (MODEL_DIR / "models.json").is_file():
    MODEL_DIR = MODEL_DIR / "hy-mt2"

REQUESTS = [
    ("zh->en", "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n明天上午九点半开会，请提前十分钟到达会议室。"),
    ("en->zh", "将以下文本翻译为中文，注意只需要输出翻译后的结果，不要额外解释：\n\nThe edge NPU processes multiple translation requests concurrently."),
    ("en->fr", "Translate the following text into French. Note that you should only output the translated result without any additional explanation:\n\nGood morning, everyone. Let us begin the review."),
    ("zh->ja", "将以下文本翻译为日语，注意只需要输出翻译后的结果，不要额外解释：\n\n感谢您参加今天的发布会，欢迎体验端侧翻译模型。"),
]

print_lock = threading.Lock()


def run_one(model: LanguageModel, label: str, prompt: str) -> tuple[str, str]:
    with model.generate_stream(
        [{"role": "user", "content": prompt}],
        do_sample=True,
        temperature=0.7,
        top_p=0.6,
        top_k=20,
        repetition_penalty=1.05,
    ) as stream:
        for _ in stream:
            pass
        res = stream.result
    with print_lock:
        print(f"[{label}] {res.text}")
    return label, res.text


with LanguageModel.from_pretrained(MODEL_DIR, max_concurrency=4) as model:
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(run_one, model, label, prompt) for label, prompt in REQUESTS]
        for fut in futures:
            fut.result()
