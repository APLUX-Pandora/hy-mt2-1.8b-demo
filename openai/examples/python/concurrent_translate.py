"""Concurrent multi-client streaming translation (start server with: sh openai/start.sh --max-concurrency 4)."""
from concurrent.futures import ThreadPoolExecutor
import os
import threading
from openai import OpenAI

BASE_URL = os.environ.get("OPENAI_BASE_URL", "http://localhost:7863/v1")
API_KEY = os.environ.get("OPENAI_API_KEY", "local")

REQUESTS = [
    ("zh->en", "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n明天上午九点半开会，请提前十分钟到达会议室。"),
    ("en->zh", "将以下文本翻译为中文，注意只需要输出翻译后的结果，不要额外解释：\n\nThe edge NPU processes multiple translation requests concurrently."),
    ("en->fr", "Translate the following text into French. Note that you should only output the translated result without any additional explanation:\n\nGood morning, everyone. Let us begin the review."),
    ("zh->ja", "将以下文本翻译为日语，注意只需要输出翻译后的结果，不要额外解释：\n\n感谢您参加今天的发布会，欢迎体验端侧翻译模型。"),
]

print_lock = threading.Lock()


def run_one(label: str, prompt: str) -> str:
    client = OpenAI(base_url=BASE_URL, api_key=API_KEY)
    stream = client.chat.completions.create(
        model="Hy-MT2-1.8B",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        top_p=0.6,
        extra_body={"top_k": 20, "repetition_penalty": 1.05},
        stream=True,
    )
    parts = []
    for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            parts.append(delta)
    text = "".join(parts)
    with print_lock:
        print(f"[{label}] {text}")
    return text


with ThreadPoolExecutor(max_workers=4) as pool:
    futures = [pool.submit(run_one, label, prompt) for label, prompt in REQUESTS]
    for fut in futures:
        fut.result()
