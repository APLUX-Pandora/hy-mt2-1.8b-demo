"""Compare default parallel initialization (async_init=True) with single-threaded loading (async_init=False)."""
import argparse
import time
from pandora_hy_mt2_1_8b import LanguageModel

DEFAULT_MODEL_FILE = "models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu"


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel model loading demo for Hy-MT2-1.8B (PNPU).")
    parser.add_argument("--model-file", default=DEFAULT_MODEL_FILE, help="Path to encrypted .pnpu model file")
    parser.add_argument("--load-threads", type=int, default=3, help="Parallel loading threads (default: 3)")
    args = parser.parse_args()

    prompt = "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n端侧加速引擎支持并行加载以缩短冷启动时间。"

    t0 = time.perf_counter()
    with LanguageModel.from_pretrained(args.model_file, async_init=True, load_threads=args.load_threads) as model:
        t_async = (time.perf_counter() - t0) * 1000.0
        res_async = model.generate(
            [{"role": "user", "content": prompt}],
            do_sample=True,
            temperature=0.7,
            top_p=0.6,
            top_k=20,
            repetition_penalty=1.05,
        )
        print(f"async_init=True  (load_threads={model.capabilities['load_threads']}): {t_async:.1f} ms -> {res_async.text}")

    t1 = time.perf_counter()
    with LanguageModel.from_pretrained(args.model_file, async_init=False) as model:
        t_sync = (time.perf_counter() - t1) * 1000.0
        res_sync = model.generate(
            [{"role": "user", "content": prompt}],
            do_sample=True,
            temperature=0.7,
            top_p=0.6,
            top_k=20,
            repetition_penalty=1.05,
        )
        print(f"async_init=False (load_threads={model.capabilities['load_threads']}): {t_sync:.1f} ms -> {res_sync.text}")


if __name__ == "__main__":
    main()
