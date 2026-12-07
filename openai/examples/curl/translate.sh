#!/bin/sh
set -eu
BASE_URL="${OPENAI_BASE_URL:-http://localhost:7863/v1}"
API_KEY="${OPENAI_API_KEY:-local}"

curl -sS "$BASE_URL/chat/completions" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_KEY" \
  -d '{
    "model": "Hy-MT2-1.8B",
    "messages": [
      {
        "role": "user",
        "content": "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n明天上午九点半开会，请提前十分钟到达会议室。"
      }
    ],
    "temperature": 0.7,
    "top_p": 0.6,
    "top_k": 20,
    "repetition_penalty": 1.05
  }'
echo
