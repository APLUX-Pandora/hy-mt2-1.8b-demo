"""OpenAI-compatible pure HTTP API server for Hy-MT2-1.8B (stateless single-turn translation)."""
from __future__ import annotations

import argparse
from pathlib import Path

from pandora_hy_mt2_1_8b import LanguageModel
from pandora_openai import serve


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Serve Hy-MT2-1.8B over a stateless OpenAI-compatible HTTP API (default port 7863)."
    )
    parser.add_argument("--model-dir", default="models", help="Path to the downloaded model directory.")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0).")
    parser.add_argument("--port", type=int, default=7863, help="Listen port (default: 7863).")
    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=1,
        help="Maximum concurrent requests served by one model instance (default: 1).",
    )
    parser.add_argument(
        "--async-init",
        action="store_true",
        help="Enable asynchronous multi-shard model initialization (default: disabled).",
    )
    parser.add_argument("--store-dir", default=None, help="Directory for TLS certificates (default: run).")
    parser.add_argument("--api-key-file", default=None, help="Path to API key file for remote HTTPS access.")
    args = parser.parse_args(argv)
    if args.max_concurrency <= 0:
        parser.error("--max-concurrency must be a positive integer")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    model_dir = Path(args.model_dir)
    if not (model_dir / "models.json").is_file() and (model_dir / "hy-mt2" / "models.json").is_file():
        model_dir = model_dir / "hy-mt2"

    with LanguageModel.from_pretrained(
        model_dir,
        max_concurrency=args.max_concurrency,
        async_init=args.async_init,
    ) as model:
        serve(
            model,
            model_id="Hy-MT2-1.8B",
            host=args.host,
            port=args.port,
            web=None,
            api_key_file=args.api_key_file,
            store_dir=args.store_dir or "run",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
