"""Call the OpenAI API server started with `sh openai/start.sh --async-init`."""
import os
from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7863/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "local"),
)

prompt = (
    "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n"
    "会议明天上午九点半开始，请提前十分钟到达。"
)

reply = client.chat.completions.create(
    model="Hy-MT2-1.8B",
    messages=[{"role": "user", "content": prompt}],
    temperature=0.7,
    top_p=0.6,
    extra_body={"top_k": 20, "repetition_penalty": 1.05},
)
print(reply.choices[0].message.content)
