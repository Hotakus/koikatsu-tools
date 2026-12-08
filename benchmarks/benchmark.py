"""Entry wrapper: ``python benchmarks/benchmark.py`` runs the same code as ``kktools benchmark``."""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
sys.path.insert(0, PROJECT_ROOT)

from kktools import benchmark  # noqa: E402


def build_parser():
    parser = argparse.ArgumentParser(description="benchmark kktools commands against a card library")
    parser.add_argument("--game", default=None, help="game root (default: set-game-dir config or KKTOOLS_GAME)")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--limit", type=int, default=0, help="only the first N cards of each kind")
    parser.add_argument("--sort", choices=["score", "total", "ms_per_mb", "size"], default="score")
    parser.add_argument("--order", choices=["asc", "desc"], default="asc")
    parser.add_argument("--out-dir", default=HERE)
    parser.add_argument("--read-index", default=None)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    meta = benchmark.run(
        game=args.game,
        repeat=args.repeat,
        limit=args.limit,
        sort_by=args.sort,
        order=args.order,
        out_dir=args.out_dir,
        index_path=args.read_index,
    )
    print(
        json.dumps(
            {
                "out_dir": args.out_dir,
                "repeat": args.repeat,
                "sort": args.sort,
                "order": args.order,
                **meta,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
