"""Command line interface: ``python -m kt <command>``."""

import argparse
import json
import os
import sys

from pathlib import Path

from . import card as card_mod
from . import cleanup as cleanup_mod
from . import config as config_mod
from . import deps as deps_mod
from . import install as install_mod
from . import mods_index as index_mod
from . import unpack as unpack_mod
from . import verify as verify_mod

MAIN_EXAMPLES = [
    "kktools set-game-dir \"D:\\Games\\...\\Koikatsu Sunshine EX BetterRepack R13\"",
    "kktools index \"D:\\Games\\...\\mods\" --out .\\index.json",
    "kktools card \".\\卡.png\"",
    "kktools deps \".\\卡.png\" --read-index .\\index.json",
    "kktools install --cards \".\\卡.png\" --dry-run",
    "kktools search \"葛城\"",
    "kktools download \"https://t.me/KKDOC/3249\" --out-dir .\\downloads",
]

EXAMPLES = {
    "card": "示例：kktools card \".\\卡.png\"",
    "index": "示例：kktools index \"D:\\Games\\...\\mods\" --out .\\index.json",
    "deps": "示例：kktools deps \".\\卡.png\" --read-index .\\index.json",
    "verify": "示例：kktools verify \".\\卡.png\" \".\\a.zipmod\"",
    "install": "示例：kktools install --cards \".\\卡.png\" --zipmods \".\\a.zipmod\" --dry-run",
    "unpack": "示例：kktools unpack \".\\pack.zipmod\" --dest .\\out",
    "search": "示例：kktools search \"葛城\"",
    "download": "示例：kktools download \"https://t.me/KKDOC/3249\" --out-dir .\\downloads",
    "clean": "示例：kktools clean --dry-run",
    "benchmark": "示例：kktools benchmark --sort score --order asc",
    "set-game-dir": "示例：kktools set-game-dir \"D:\\Games\\...\\Koikatsu Sunshine EX BetterRepack R13\"",
    "config": "示例：kktools config",
}


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        print("%s: error: %s" % (self.prog, message), file=sys.stderr)
        if self.epilog:
            print("", file=sys.stderr)
            print(self.epilog, file=sys.stderr)
        raise SystemExit(2)


def _emit(payload):
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def cmd_card(args):
    cards = [card_mod.read_card(path, with_payload=args.payload) for path in args.paths]
    if args.payload:
        for item in cards:
            payload = item.get("payload") or {}
            item["payload"] = {name: raw.hex() for name, raw in payload.items()}
            preview = item.get("preview")
            item["preview"] = preview.hex() if preview else None
    _emit(cards)


def _game_mods():
    game = config_mod.game_root()
    if not game:
        return None
    return os.path.join(game, "mods")


def cmd_index(args):
    mods = args.dir or _game_mods()
    if not mods:
        raise ValueError("未设置游戏目录：先运行 kktools set-game-dir <游戏目录>，或直接传 mods 目录")
    if not os.path.isdir(mods):
        raise ValueError("index 需要一个 mods 目录：%s" % mods)
    cache = args.cache or os.path.join(mods, ".kktools-cache.json")
    index, scanned = index_mod.build_index(mods, cache)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(index, handle, ensure_ascii=False, indent=1, sort_keys=True)
    _emit({"dir": mods, "cache": cache, "index_out": args.out, "scanned": scanned, "guids": len(index)})


def cmd_deps(args):
    with open(args.read_index, encoding="utf-8") as handle:
        index = json.load(handle)
    _emit(deps_mod.check_cards(args.paths, index))


def cmd_verify(args):
    reports = []
    for path in args.paths:
        with open(path, "rb") as handle:
            data = handle.read()
        if verify_mod.card_is_complete(data):
            reports.append(verify_mod.verify_card(path))
        else:
            reports.append(verify_mod.verify_zipmod(path))
    _emit(reports)


def _resolve_game(value):
    game = value or config_mod.game_root()
    if not game:
        raise ValueError("未设置游戏目录：先运行 kktools set-game-dir <游戏目录>，或传 --game")
    return game


def cmd_install(args):
    if not args.cards and not args.zipmods:
        raise ValueError("install 需要 --cards 或 --zipmods")
    game = _resolve_game(args.game)
    index = None
    if args.read_index and os.path.exists(args.read_index):
        with open(args.read_index, encoding="utf-8") as handle:
            index = json.load(handle)
    plan = install_mod.plan_install(args.cards, args.zipmods, game, index, args.policy)
    if not args.dry_run:
        for item in plan["cards"]:
            install_mod.install_card(item)
        for item in plan["zipmods"]:
            install_mod.install_zipmod(item)
        changed = plan["zipmods"]
        if changed:
            mods = os.path.join(game, "mods")
            if os.path.isdir(mods):
                cache = os.path.join(mods, ".kktools-cache.json")
                refreshed, scanned = index_mod.build_index(mods, cache)
                if args.read_index:
                    with open(args.read_index, "w", encoding="utf-8") as handle:
                        json.dump(refreshed, handle, ensure_ascii=False, indent=1, sort_keys=True)
                plan["index_refreshed"] = {
                    "path": args.read_index,
                    "scanned": scanned,
                    "guids": len(refreshed),
                }
    _emit(plan)


def cmd_unpack(args):
    _emit({"archive": args.archive, "dest": args.dest, "files": unpack_mod.unpack(args.archive, args.dest)})


def cmd_search(args):
    from . import kksearch as kksearch_mod

    _emit(kksearch_mod.search(args.query, source=args.source, limit=args.limit, proxy=args.proxy))


def cmd_download(args):
    from . import kkget
    from . import kkget

    _emit(kkget.download(
        args.url,
        out_dir=args.out_dir,
        overwrite=args.overwrite,
        mirror=args.mirror,
        proxy=args.proxy,
    ))


def cmd_clean(args):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    downloads = Path(args.dir or os.path.join(root, "downloads"))
    benchmarks = Path(os.path.join(root, "benchmarks"))
    dry_run = not args.yes
    result = cleanup_mod.run(downloads, benchmarks, include_benchmarks=args.benchmarks, dry_run=dry_run)
    result.update({
        "dir": str(downloads),
        "dry_run": dry_run,
        "total_mb": round(result["total_bytes"] / (1024 * 1024), 2),
    })
    _emit(result)


def cmd_benchmark(args):
    from . import benchmark as bench_mod

    game = args.game or config_mod.game_root() or bench_mod.default_game()
    if not game:
        raise ValueError("未设置游戏目录：先运行 kktools set-game-dir <游戏目录>，或传 --game")
    out_dir = args.out_dir or os.getcwd()
    meta = bench_mod.run(
        game=game,
        repeat=args.repeat,
        limit=args.limit,
        sort_by=args.sort,
        order=args.order,
        out_dir=out_dir,
        verbose=True,
    )
    _emit({"out_dir": out_dir, "repeat": args.repeat, "sort": args.sort, "order": args.order, **meta})


def cmd_set_game_dir(args):
    root = os.path.abspath(args.dir)
    if not os.path.isdir(root):
        raise ValueError("不是一个目录：%s" % root)
    warnings = []
    if not any(os.path.isdir(os.path.join(root, name)) for name in ("UserData", "mods")):
        warnings.append("目录里没有 UserData/ 或 mods/，确认这是游戏根目录")
    data = config_mod.load_config()
    data["game_root"] = root
    config_mod.save_config(data)
    _emit({"game_root": root, "config": config_mod.CONFIG_PATH, "warnings": warnings})


def cmd_config(_args):
    _emit({
        "config": config_mod.CONFIG_PATH,
        "exists": os.path.exists(config_mod.CONFIG_PATH),
        "game_root": config_mod.game_root(),
    })


def _sub(sub, name, help_text):
    return sub.add_parser(
        name,
        help=help_text,
        epilog=EXAMPLES[name],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )


def build_parser():
    parser = _Parser(prog="kktools", description="Koikatsu card and mod tooling")
    sub = parser.add_subparsers(dest="command", parser_class=_Parser)

    p = _sub(sub, "card", "parse card files")
    p.add_argument("paths", nargs="+")
    p.add_argument("--payload", action="store_true", help="include raw block payloads")
    p.set_defaults(func=cmd_card)

    p = _sub(sub, "index", "scan a mods directory into a guid index")
    p.add_argument("dir", nargs="?", help="mods dir (default: <game root from set-game-dir>/mods)")
    p.add_argument("--out", required=True, help="write the guid index JSON (for deps/install)")
    p.add_argument("--cache", help="incremental cache file (default: <dir>/.kktools-cache.json)")
    p.set_defaults(func=cmd_index)

    p = _sub(sub, "deps", "check card mod dependencies")
    p.add_argument("paths", nargs="+")
    p.add_argument("--read-index", required=True, help="guid index written by kktools index")
    p.set_defaults(func=cmd_deps)

    p = _sub(sub, "verify", "verify cards and zipmods")
    p.add_argument("paths", nargs="+")
    p.set_defaults(func=cmd_verify)

    p = _sub(sub, "install", "install cards and zipmods into a game folder")
    p.add_argument("--game", help="game root (default: from set-game-dir)")
    p.add_argument("--cards", nargs="*", default=[])
    p.add_argument("--zipmods", nargs="*", default=[])
    p.add_argument("--read-index", help="guid index written by kktools index")
    p.add_argument("--policy", choices=["skip", "overwrite", "keep-both"], default="skip")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_install)

    p = _sub(sub, "unpack", "extract an archive")
    p.add_argument("archive")
    p.add_argument("--dest", required=True)
    p.set_defaults(func=cmd_unpack)

    p = _sub(sub, "search", "search KK Archive, BepisDB and KKDOC")
    p.add_argument("query")
    p.add_argument("--source", default="all", help="all or a source name from sources.json")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--proxy", help="HTTP(S) proxy for every request")
    p.set_defaults(func=cmd_search)

    p = _sub(sub, "download", "download a file behind a search-result link")
    p.add_argument("url", help="t.me, db.bepis.moe or koikatsucards.com link")
    p.add_argument("--out-dir", help="destination directory (default: downloads/ next to the project)")
    p.add_argument("--overwrite", action="store_true", help="replace an existing file")
    p.add_argument("--mirror", help="only use this Telegram mirror (telegramdownload.org, tg.i-c-a.su)")
    p.add_argument("--proxy", help="HTTP(S) proxy for every request")
    p.set_defaults(func=cmd_download)

    p = _sub(sub, "clean", "list downloaded files, delete them with --yes")
    p.add_argument("--dir", help="downloads directory (default: <project>/downloads)")
    p.add_argument("--dry-run", action="store_true", help="only list files (default)")
    p.add_argument("--yes", action="store_true", help="actually delete")
    p.add_argument("--benchmarks", action="store_true", help="also remove benchmark results")
    p.set_defaults(func=cmd_clean)

    p = _sub(sub, "benchmark", "benchmark card commands against a card library")
    p.add_argument("--game", default=None, help="game root (default: from set-game-dir or KKTOOLS_GAME)")
    p.add_argument("--out-dir", default=None)
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--limit", type=int, default=0, help="only the first N cards of each kind")
    p.add_argument("--sort", choices=["score", "total", "ms_per_mb", "size"], default="score")
    p.add_argument("--order", choices=["asc", "desc"], default="asc")
    p.set_defaults(func=cmd_benchmark)

    p = _sub(sub, "set-game-dir", "remember the default game root")
    p.add_argument("dir")
    p.set_defaults(func=cmd_set_game_dir)

    p = _sub(sub, "config", "print the configuration and its file")
    p.set_defaults(func=cmd_config)
    return parser


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    if not arguments:
        parser.print_help()
        print("\n示例：")
        for line in MAIN_EXAMPLES:
            print("  " + line)
        return 0
    args = parser.parse_args(arguments)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        args.func(args)
    except (OSError, ValueError, RuntimeError) as error:
        print("kktools %s: error: %s" % (args.command, error), file=sys.stderr)
        example = EXAMPLES.get(getattr(args, "command", None) or "")
        if example:
            print("", file=sys.stderr)
            print(example, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
