"""Translate between two non-Chinese languages using the PNPU SDK."""
import argparse
from pandora_hy_mt2_1_8b import LanguageModel

DEFAULT_MODEL_FILE = "models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu"


def main() -> None:
    parser = argparse.ArgumentParser(description="Non-Chinese translation with Hy-MT2-1.8B (PNPU).")
    parser.add_argument("--model-file", default=DEFAULT_MODEL_FILE, help="Path to encrypted .pnpu model file")
    args = parser.parse_args()

    target_language = "French"
    source_text = "The meeting starts at nine thirty tomorrow morning. Please arrive ten minutes early."
    prompt = (
        f"Translate the following text into {target_language}. "
        "Note that you should only output the translated result "
        f"without any additional explanation:\n\n{source_text}"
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
