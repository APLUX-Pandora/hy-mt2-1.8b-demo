"""Translate English -> French through the OpenAI-compatible HTTP API (streamed)."""
import os
from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7863/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "local"),
)

target_language = "French"
source_text = "The meeting starts at nine thirty tomorrow morning. Please arrive ten minutes early. We will send the discussion results to all colleagues afterward."
prompt = (
    f"Translate the following text into {target_language}. "
    "Note that you should only output the translated result "
    f"without any additional explanation:\n\n{source_text}"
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
