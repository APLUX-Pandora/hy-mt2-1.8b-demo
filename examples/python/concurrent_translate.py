"""Concurrent stateless streaming translation with single-stream cancellation isolation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pandora_hy_mt2_1_8b import LanguageModel

DEFAULT_MODEL_FILE = "models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu"

PROMPTS = [
    "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n今天天气晴朗，适合外出散步。",
    "将以下文本翻译为日语，注意只需要输出翻译后的结果，不要额外解释：\n\n请在周五下午三点前提交项目进度报告。",
    "Translate the following text into French. Note that you should only output the translated result without any additional explanation:\n\nThe train departs from platform four at noon.",
    "Translate the following text into German. Note that you should only output the translated result without any additional explanation:\n\nPlease verify the sensor readings before starting the test.",
]


def run_one(model: LanguageModel, idx: int, prompt: str, cancel_early: bool = False) -> tuple[int, str, str]:
    with model.generate_stream(
        [{"role": "user", "content": prompt}],
        do_sample=True,
        temperature=0.7,
        top_p=0.6,
        top_k=20,
        repetition_penalty=1.05,
    ) as stream:
        chunks = []
        for step, update in enumerate(stream, 1):
            if update.delta:
                chunks.append(update.delta)
            if cancel_early and step >= 2:
                stream.close()
                return idx, "cancelled", "".join(chunks)
        return idx, stream.result.finish_reason, stream.result.text


def main() -> None:
    parser = argparse.ArgumentParser(description="Concurrent stateless translation with Hy-MT2-1.8B (PNPU).")
    parser.add_argument("--model-file", default=DEFAULT_MODEL_FILE, help="Path to encrypted .pnpu model file")
    parser.add_argument("--max-concurrency", type=int, default=4, help="Concurrent slots (default: 4)")
    args = parser.parse_args()

    with LanguageModel.from_pretrained(args.model_file, max_concurrency=args.max_concurrency) as model:
        with ThreadPoolExecutor(max_workers=len(PROMPTS)) as pool:
            futures = [
                pool.submit(run_one, model, i, p, cancel_early=(i == 1))
                for i, p in enumerate(PROMPTS)
            ]
            for fut in futures:
                idx, reason, text = fut.result()
                print(f"[{idx}] finish_reason={reason}: {text}")


if __name__ == "__main__":
    main()
