"""Benchmark helpers: per-card timing, efficiency scoring and result writers.

The score is based on ``ms/MB`` (cost per megabyte) so card size does not
dominate the ranking; ``total_ms`` stays as a reference column.
"""

import csv
import json
import os
import statistics
import sys
import tempfile
import time

from .card import read_card
from .deps import check_card
from .install import plan_card
from .mods_index import build_index
from .unpack import unpack
from .verify import verify_card

GAME_ENV_VAR = "KKTOOLS_GAME"


def default_game():
    """Return the game root from the KKTOOLS_GAME environment variable, if set."""
    return os.environ.get(GAME_ENV_VAR)

SORT_KEYS = {"score": "score", "total": "total_ms", "ms_per_mb": "ms_per_mb", "size": "size_mb"}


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


def score_rows(rows, sort_by="score", order="asc"):
    """Attach ms_per_mb and an efficiency score (100 = cheapest per MB), then sort."""
    if sort_by not in SORT_KEYS:
        raise ValueError("unknown sort key: %s" % sort_by)
    if order not in ("asc", "desc"):
        raise ValueError("unknown order: %s" % order)
    ratios = [row["total_ms"] / max(row["size_mb"], 0.01) for row in rows]
    rmin, rmax = min(ratios), max(ratios)
    span = (rmax - rmin) or 1.0
    for row, ratio in zip(rows, ratios):
        row["ms_per_mb"] = round(ratio, 2)
        row["score"] = round(100.0 * (rmax - ratio) / span, 1)
    key = SORT_KEYS[sort_by]
    rows.sort(key=lambda row: row[key], reverse=(order == "desc"))
    return rows


def _per_card_bench(cards, category, index, repeat, female, coordinate, progress=None):
    rows = []
    for path in cards:
        if progress:
            progress(path)
        size = os.path.getsize(path)
        timings = {"card": [], "deps": [], "verify": [], "install_dry": []}
        for _ in range(repeat):
            timings["card"].append(timed(lambda: read_card(path)))
            timings["deps"].append(timed(lambda: check_card(path, index)))
            timings["verify"].append(timed(lambda: verify_card(path)))
            timings["install_dry"].append(timed(lambda: plan_card(path, female, coordinate, "skip")))
        rows.append(
            {
                "card": os.path.basename(path),
                "category": category,
                "size_mb": round(size / (1024 * 1024), 1),
                "card_ms": round(statistics.median(timings["card"]) * 1000, 1),
                "deps_ms": round(statistics.median(timings["deps"]) * 1000, 1),
                "verify_ms": round(statistics.median(timings["verify"]) * 1000, 1),
                "install_dry_ms": round(statistics.median(timings["install_dry"]) * 1000, 1),
            }
        )
        rows[-1]["total_ms"] = round(
            rows[-1]["card_ms"] + rows[-1]["deps_ms"] + rows[-1]["verify_ms"] + rows[-1]["install_dry_ms"], 1
        )
    return rows


def _bench_mods_index(mods_dir, cache_path):
    cold = timed(lambda: build_index(mods_dir, cache_path, use_cache=False))
    warm = timed(lambda: build_index(mods_dir, cache_path, use_cache=True))
    return {"cold_s": round(cold, 2), "warm_s": round(warm, 2), "cache": cache_path}


def _bench_unpack(sample_zipmod):
    if not sample_zipmod or not os.path.exists(sample_zipmod):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        return {
            "sample": os.path.basename(sample_zipmod),
            "seconds": round(timed(lambda: unpack(sample_zipmod, tmp)), 3),
        }


def _find_zipmod(mods_dir):
    for root, _dirs, files in os.walk(mods_dir):
        for name in files:
            if name.lower().endswith(".zipmod"):
                return os.path.join(root, name)
    return None


def write_csv(rows, path):
    fields = [
        "rank",
        "card",
        "category",
        "size_mb",
        "card_ms",
        "deps_ms",
        "verify_ms",
        "install_dry_ms",
        "total_ms",
        "ms_per_mb",
        "score",
    ]
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for position, row in enumerate(rows, 1):
            row["rank"] = position
            writer.writerow(row)


def write_markdown(rows, meta, path):
    character = [row for row in rows if row["category"] == "character"]
    coordinate = [row for row in rows if row["category"] == "coordinate"]
    lines = [
        "# Benchmark 结果",
        "",
        "- 引擎：Python %s" % sys.version.split()[0],
        "- 重复次数：%d（取中位数）" % meta["repeat"],
        "- 角色卡 %d 张 / 服装卡 %d 张" % (meta["n_character"], meta["n_coordinate"]),
        "- 排序：%s（%s）" % (meta["sort"], "降序" if meta["order"] == "desc" else "升序"),
        "- 本次 benchmark 总耗时：%.2f s（不含结果写入）" % meta.get("total_s", 0.0),
        "",
        "## 评分",
        "",
        "- `total` = card + deps + verify + install --dry-run（ms），参考列",
        "- `ms/MB` = total / 卡片大小，单位数据成本",
        "- `Score` = 100 × (max_ratio − ratio) / (max_ratio − min_ratio)，100 = 单位成本最低（效率最高），0 = 最高",
        "- 评分只看 `ms/MB`，不随卡片大小倾斜",
        "",
        "## 逐卡评分",
        "",
        "| # | 卡 | 类型 | 大小 MB | card | deps | verify | install | total | ms/MB | Score |",
        "|---:|------|------|------:|------:|------:|------:|------:|------:|------:|------:|",
    ]
    for position, row in enumerate(rows, 1):
        lines.append(
            "| %d | %s | %s | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f | %.2f | %.1f |"
            % (
                position,
                row["card"],
                "角色" if row["category"] == "character" else "服装",
                row["size_mb"],
                row.get("card_ms", 0.0),
                row.get("deps_ms", 0.0),
                row.get("verify_ms", 0.0),
                row.get("install_dry_ms", 0.0),
                row["total_ms"],
                row["ms_per_mb"],
                row["score"],
            )
        )

    def stats(values):
        return "| %s | %d | %.1f | %.1f | %.1f | %.1f |" % (
            "角色" if values is character else "服装",
            len(values),
            min(row["total_ms"] for row in values),
            statistics.median(row["total_ms"] for row in values),
            statistics.mean(row["total_ms"] for row in values),
            max(row["total_ms"] for row in values),
        )

    lines.extend(
        [
            "",
            "## 分类统计（total，ms）",
            "",
            "| 类型 | 卡数 | min | 中位 | 均值 | max |",
            "|------|------:|------:|------:|------:|------:|",
            stats(character),
            stats(coordinate),
            "",
            "## 分类统计（ms/MB）",
            "",
            "| 类型 | 卡数 | min | 中位 | 均值 | max |",
            "|------|------:|------:|------:|------:|------:|",
        ]
    )
    for values in (character, coordinate):
        lines.append(
            "| %s | %d | %.2f | %.2f | %.2f | %.2f |"
            % (
                "角色" if values is character else "服装",
                len(values),
                min(row["ms_per_mb"] for row in values),
                statistics.median(row["ms_per_mb"] for row in values),
                statistics.mean(row["ms_per_mb"] for row in values),
                max(row["ms_per_mb"] for row in values),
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


def run(
    game=None,
    repeat=3,
    limit=0,
    sort_by="score",
    order="asc",
    out_dir=None,
    index_path=None,
    verbose=False,
):
    """Benchmark the card library and write ``results.csv`` / ``results.md``."""
    start = time.perf_counter()
    game = game or default_game()
    if not game:
        raise ValueError("未设置游戏目录：先运行 kktools set-game-dir <游戏目录>，或传 --game")
    out_dir = out_dir or os.getcwd()
    female = os.path.join(game, "UserData", "chara", "female")
    coordinate = os.path.join(game, "UserData", "coordinate")
    mods_dir = os.path.join(game, "mods")
    index_path = index_path or os.path.join(out_dir, "mods_index.json")
    cache_path = os.path.join(out_dir, "mods_index_cache.json")

    if not os.path.exists(index_path):
        index, _ = build_index(mods_dir, cache_path)
        with open(index_path, "w", encoding="utf-8") as handle:
            json.dump(index, handle, ensure_ascii=False)
    with open(index_path, encoding="utf-8") as handle:
        index = json.load(handle)

    character_cards = collect_cards(female)
    coordinate_cards = collect_cards(coordinate)
    if limit:
        character_cards = character_cards[:limit]
        coordinate_cards = coordinate_cards[:limit]

    total = len(character_cards) + len(coordinate_cards)
    done = {"count": 0}

    def progress(path):
        done["count"] += 1
        print("[%d/%d] %s" % (done["count"], total, os.path.basename(path)), file=sys.stderr)

    hook = progress if verbose else None
    rows = _per_card_bench(character_cards, "character", index, repeat, female, coordinate, hook)
    rows.extend(_per_card_bench(coordinate_cards, "coordinate", index, repeat, female, coordinate, hook))
    score_rows(rows, sort_by, order)

    meta = {
        "game": game,
        "total_s": round(time.perf_counter() - start, 2),
        "repeat": repeat,
        "n_character": len(character_cards),
        "n_coordinate": len(coordinate_cards),
        "sort": sort_by,
        "order": order,
        "mods_index": _bench_mods_index(mods_dir, cache_path),
        "unpack": _bench_unpack(_find_zipmod(mods_dir)),
    }

    os.makedirs(out_dir, exist_ok=True)
    write_csv(rows, os.path.join(out_dir, "results.csv"))
    write_markdown(rows, meta, os.path.join(out_dir, "results.md"))
    return meta
