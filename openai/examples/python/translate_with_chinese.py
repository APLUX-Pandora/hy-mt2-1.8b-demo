"""Translate Chinese <-> English through the OpenAI-compatible HTTP API (streamed)."""
import os
from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7863/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "local"),
)

TRANSLATIONS = (
    ("英语", "明天上午九点半开会，请提前十分钟到达会议室。会议结束后，我们会把讨论结果发给所有同事。"),
    ("中文", "The meeting starts at nine thirty tomorrow morning. Please arrive ten minutes early. We will send the discussion results to all colleagues afterward."),
)

for target_language, source_text in TRANSLATIONS:
    prompt = (
        f"将以下文本翻译为{target_language}，"
        f"注意只需要输出翻译后的结果，不要额外解释：\n\n{source_text}"
    )
    stream = client.chat.completions.create(
        model="Hy-MT2-1.8B",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        top_p=0.6,
        extra_body={"top_k": 20, "repetition_penalty": 1.05},
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            print(delta, end="", flush=True)
    print()
