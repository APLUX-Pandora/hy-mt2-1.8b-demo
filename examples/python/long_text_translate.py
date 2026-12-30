"""Long-document translation using 2,000-character natural-boundary splitting + dynamic token budget."""
import argparse
import re
from pandora_hy_mt2_1_8b import LanguageModel

DEFAULT_MODEL_FILE = "models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu"

SAMPLE_PARAGRAPH = (
    "端侧大语言模型部署面临算力、内存带宽与功耗的多重约束。"
    "通过将模型权重与计算图离线编译为面向专用神经网络处理器的加密指令表示，"
    "应用可以在无网络环境下稳定完成多语种文档翻译与实时流式输出。"
    "当待翻译文档超过单次请求的建议长度时，按自然段落与句末标点切分为多个独立片段，"
    "并结合模型动态上报的可用上下文容量对每段进行词元预算校验，即可在不丢失原文内容的前提下连续输出译文。\n\n"
)


def split_once(text: str, limit: int) -> tuple[str, str]:
    head = text[:limit]
    patterns = (
        (r"\n[ \t]*\n+", 0.8),
        (r"[。！？؟][”’\"\']?\s*|[.!?](?:[”’\"\']?\s+|$)", 0.5),
        (r"\s+", 0.33),
    )
    for pattern, fraction in patterns:
        cuts = [m.end() for m in re.finditer(pattern, head) if m.end() >= max(1, int(limit * fraction))]
        if cuts:
            cut = cuts[-1]
            return text[:cut], text[cut:]
    return text[:limit], text[limit:]


def build_prompt(text: str, target_language: str) -> str:
    return (
        f"将以下文本翻译为{target_language}，"
        f"注意只需要输出翻译后的结果，不要额外解释：\n\n{text}"
    )


def plan_segments(model: LanguageModel, document: str, target_language: str, char_limit: int = 2000) -> list[str]:
    usable = int(model.capabilities["context_usable_tokens"])
    token_budget = max(512, usable // 2)
    pending: list[str] = []
    rest = document
    while len(rest) > char_limit:
        left, rest = split_once(rest, char_limit)
        pending.append(left)
    if rest:
        pending.append(rest)

    planned: list[str] = []
    while pending:
        piece = pending.pop(0)
        if piece.strip():
            plan = model.count_tokens([{"role": "user", "content": build_prompt(piece.strip(), target_language)}])
            if plan["input_tokens"] > token_budget and len(piece.strip()) > 1:
                left, right = split_once(piece, max(1, len(piece) // 2))
                pending[:0] = [left, right]
                continue
        planned.append(piece)
    return planned


def main() -> None:
    parser = argparse.ArgumentParser(description="Long-document segmented translation with Hy-MT2-1.8B (PNPU).")
    parser.add_argument("--model-file", default=DEFAULT_MODEL_FILE, help="Path to encrypted .pnpu model file")
    parser.add_argument("--char-limit", type=int, default=2000, help="Target character limit per segment (default: 2000)")
    args = parser.parse_args()

    # Build a >2,000-character document (~2,400 chars) to demonstrate automatic segmentation.
    document = (SAMPLE_PARAGRAPH * 15).strip()
    target_language = "英语"

    with LanguageModel.from_pretrained(args.model_file) as model:
        segs = plan_segments(model, document, target_language, char_limit=args.char_limit)
        print(
            f"Document length: {len(document)} chars -> {len(segs)} segments "
            f"(context_usable_tokens={model.capabilities['context_usable_tokens']})"
        )
        translated_parts: list[str] = []
        for idx, piece in enumerate(segs, 1):
            if not piece.strip():
                translated_parts.append(piece)
                continue
            prompt = build_prompt(piece.strip(), target_language)
            seg_chunks: list[str] = []
            with model.generate_stream(
                [{"role": "user", "content": prompt}],
                do_sample=True,
                temperature=0.7,
                top_p=0.6,
                top_k=20,
                repetition_penalty=1.05,
            ) as stream:
                for update in stream:
                    if update.delta:
                        seg_chunks.append(update.delta)
                res = stream.result
            translated_parts.append("".join(seg_chunks))
            stats = dict(res.statistics or {})
            print(
                f"Segment {idx}/{len(segs)}: chars={len(piece)} "
                f"finish_reason={res.finish_reason} generated_tokens={stats.get('generated_tokens')}"
            )
        full_translation = "\n\n".join(p.strip() for p in translated_parts if p.strip())
        print("\n--- Translated preview (first 400 chars) ---")
        print(full_translation[:400])


if __name__ == "__main__":
    main()
