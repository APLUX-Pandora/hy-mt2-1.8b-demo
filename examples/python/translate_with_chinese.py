"""Translate between Chinese and another language using the PNPU SDK."""
import argparse
from pandora_hy_mt2_1_8b import LanguageModel

DEFAULT_MODEL_FILE = "models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu"


def main() -> None:
    parser = argparse.ArgumentParser(description="Chinese-related translation with Hy-MT2-1.8B (PNPU).")
    parser.add_argument("--model-file", default=DEFAULT_MODEL_FILE, help="Path to encrypted .pnpu model file")
    args = parser.parse_args()

    target_language = "英语"
    source_text = "会议明天上午九点半开始，请提前十分钟到达。"
    prompt = (
        f"将以下文本翻译为{target_language}，"
        f"注意只需要输出翻译后的结果，不要额外解释：\n\n{source_text}"
    )

    with LanguageModel.from_pretrained(args.model_file) as model:
        result = model.generate(
            [{"role": "user", "content": prompt}],
            do_sample=True,
            temperature=0.7,
            top_p=0.6,
            top_k=20,
            repetition_penalty=1.05,
        )
        print(result.text)
        print(f"finish_reason={result.finish_reason} stats={dict(result.statistics or {})}")


if __name__ == "__main__":
    main()
