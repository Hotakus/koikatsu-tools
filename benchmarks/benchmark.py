"""Benchmark the offline kktools commands against the installed card library.

Times each command once per card (three repetitions, median reported) and
writes ``results.csv`` plus a Markdown table ``results.md`` next to this file.

Usage::

    python benchmarks\\benchmark.py [--game DIR] [--index FILE] [--repeat N]

Every card is measured separately; nothing is written into the game folder
(install is measured with ``--dry-run`` semantics).
"""

import argparse
import json
import os
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
sys.path.insert(0, PROJECT_ROOT)

from kktools.card import read_card  # noqa: E402
from kktools.deps import check_card  # noqa: E402
from kktools.install import plan_card  # noqa: E402
from kktools.mods_index import build_index  # noqa: E402
from kktools.unpack import unpack  # noqa: E402
from kktools.verify import verify_card  # noqa: E402

DEFAULT_GAME = r"D:\Games\[ScrewThisNoise] Koikatsu Sunshine EX BetterRepack R13"
GAME = DEFAULT_GAME
FEMALE = os.path.join(GAME, "UserData", "chara", "female")
COORD = os.path.join(GAME, "UserData", "coordinate")


def timed(func):
    start = time.perf_counter()
    func()
    return time.perf_counter() - start


def collect_cards(directory):
    if not os.path.isdir(directory):
        return []
    return [
        os.path.join(directory, name)
        for name in sorted(os.listdir(directory))
        if name.lower().endswith(".png")
    ]


def per_card_bench(cards, category, index, repeat, female, coord):
    rows = []
    for path in cards:
        size = os.path.getsize(path)
        timings = {"card": [], "deps": [], "verify": [], "install_dry": []}
        for _ in range(repeat):
            timings["card"].append(timed(lambda: read_card(path)))
            timings["deps"].append(timed(lambda: check_card(path, index)))
            timings["verify"].append(timed(lambda: verify_card(path)))
            timings["install_dry"].append(timed(lambda: plan_card(path, female, coord, "skip")))
        rows.append(
            {
                "card": os.path.basename(path),
                "category": category,
                "size_mb": round(size / (1024 * 1024), 1),
                "card_ms": round(statistics.median(timings["card"]) * 1000, 1),
                "deps_ms": round(statistics.median(timings["deps"]) * 1000, 1),
                "verify_ms": round(statistics.median(timings["verify"]) * 1000, 1),
                "install_dry_ms": round(statistics.median(timings["install_dry"]) * 1000, 1),
                "raw": {key: [round(value * 1000, 1) for value in values] for key, values in timings.items()},
            }
        )
    return rows


def bench_mods_index(mods_dir, cache_path):
    cold = timed(lambda: build_index(mods_dir, cache_path, use_cache=False))
    warm = timed(lambda: build_index(mods_dir, cache_path, use_cache=True))
    return {"cold_s": round(cold, 2), "warm_s": round(warm, 2), "cache": cache_path}


def bench_unpack(sample_zipmod):
    if not sample_zipmod or not os.path.exists(sample_zipmod):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        return {"sample": os.path.basename(sample_zipmod), "seconds": round(timed(lambda: unpack(sample_zipmod, tmp)), 3)}


def find_zipmod(mods_dir):
    for root, _dirs, files in os.walk(mods_dir):
        for name in files:
            if name.lower().endswith(".zipmod"):
                return os.path.join(root, name)
    return None


def write_csv(rows, path):
    import csv

    fields = ["card", "category", "size_mb", "card_ms", "deps_ms", "verify_ms", "install_dry_ms"]
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(rows, meta, path):
    lines = [
        "# Benchmark 结果",
        "",
        "- 引擎：Python %s" % sys.version.split()[0],
        "- 重复次数：%d（取中位数）" % meta["repeat"],
        "- 角色卡 %d 张 / 服装卡 %d 张" % (meta["n_character"], meta["n_coordinate"]),
        "",
        "## 每张卡耗时（ms）",
        "",
        "| 卡 | 类型 | 大小 MB | card | deps | verify | install --dry-run |",
        "|------|------|------:|------:|------:|------:|------:|",
    ]
    for row in rows:
        lines.append(
            "| %s | %s | %.1f | %.1f | %.1f | %.1f | %.1f |"
            % (
                row["card"],
                "角色" if row["category"] == "character" else "服装",
                row["size_mb"],
                row["card_ms"],
                row["deps_ms"],
                row["verify_ms"],
                row["install_dry_ms"],
            )
        )
    lines.extend(
        [
            "",
            "## 全局命令",
            "",
            "| 命令 | 场景 | 耗时 |",
            "|------|------|------:|",
            "| mods-index | 冷扫描（无缓存） | %.2f s |" % meta["mods_index"]["cold_s"],
            "| mods-index | 热扫描（命中缓存） | %.2f s |" % meta["mods_index"]["warm_s"],
        ]
    )
    if meta.get("unpack"):
        lines.append("| unpack | 解包 1 个 zipmod | %.3f s |" % meta["unpack"]["seconds"])
    lines.append("")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))


def main(argv=None):
    global GAME, FEMALE, COORD
    parser = argparse.ArgumentParser(description="Benchmark kktools against the installed card library")
    parser.add_argument("--game", default=DEFAULT_GAME)
    parser.add_argument("--index", default=os.path.join(HERE, "mods_index.json"))
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--limit", type=int, default=0, help="only measure the first N cards per category")
    parser.add_argument("--out-dir", default=HERE)
    args = parser.parse_args(argv)

    GAME = args.game
    FEMALE = os.path.join(GAME, "UserData", "chara", "female")
    COORD = os.path.join(GAME, "UserData", "coordinate")

    index_path = args.index
    if not os.path.exists(index_path):
        cache_path = os.path.join(args.out_dir, "mods_index_cache.json")
        index, _ = build_index(os.path.join(GAME, "mods"), cache_path)
        with open(index_path, "w", encoding="utf-8") as handle:
            json.dump(index, handle, ensure_ascii=False)
    with open(index_path, encoding="utf-8") as handle:
        index = json.load(handle)
    print("index guids:", len(index), file=sys.stderr)

    character_cards = collect_cards(FEMALE)
    coordinate_cards = collect_cards(COORD)
    if args.limit:
        character_cards = character_cards[: args.limit]
        coordinate_cards = coordinate_cards[: args.limit]
    print("character cards:", len(character_cards), "coordinate cards:", len(coordinate_cards), file=sys.stderr)

    rows = []
    rows.extend(per_card_bench(character_cards, "character", index, args.repeat, FEMALE, COORD))
    rows.extend(per_card_bench(coordinate_cards, "coordinate", index, args.repeat, FEMALE, COORD))

    meta = {
        "repeat": args.repeat,
        "n_character": len(character_cards),
        "n_coordinate": len(coordinate_cards),
        "mods_index": bench_mods_index(
            os.path.join(GAME, "mods"), os.path.join(args.out_dir, "mods_index_cache.json")
        ),
        "unpack": bench_unpack(find_zipmod(os.path.join(GAME, "mods"))),
    }

    os.makedirs(args.out_dir, exist_ok=True)
    write_csv(rows, os.path.join(args.out_dir, "results.csv"))
    write_markdown(rows, meta, os.path.join(args.out_dir, "results.md"))
    print(json.dumps({"rows": len(rows), "meta": meta}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
