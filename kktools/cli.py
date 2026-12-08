"""Command line interface: ``python -m kktools <command>``."""

import argparse
import json
import os
import sys

from . import card as card_mod
from . import deps as deps_mod
from . import install as install_mod
from . import mods_index as index_mod
from . import unpack as unpack_mod
from . import verify as verify_mod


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


def cmd_mods_index(args):
    index, scanned = index_mod.build_index(args.mods_dir, args.cache)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(index, handle, ensure_ascii=False, indent=1, sort_keys=True)
    _emit({"mods_dir": args.mods_dir, "cache": args.cache, "index_out": args.out, "scanned": scanned, "guids": len(index)})


def cmd_deps(args):
    with open(args.index, encoding="utf-8") as handle:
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


def cmd_install(args):
    index = None
    if args.index and os.path.exists(args.index):
        with open(args.index, encoding="utf-8") as handle:
            index = json.load(handle)
    plan = install_mod.plan_install(args.cards, args.zipmods, args.game, index, args.policy)
    if not args.dry_run:
        for item in plan["cards"]:
            install_mod.install_card(item)
        for item in plan["zipmods"]:
            install_mod.install_zipmod(item)
    _emit(plan)


def cmd_unpack(args):
    _emit({"archive": args.archive, "dest": args.dest, "files": unpack_mod.unpack(args.archive, args.dest)})


def cmd_benchmark(args):
    from . import benchmark as bench_mod

    game = args.game or bench_mod.default_game()
    out_dir = args.out_dir or os.getcwd()
    meta = bench_mod.run(
        game=game,
        repeat=args.repeat,
        limit=args.limit,
        sort_by=args.sort,
        order=args.order,
        out_dir=out_dir,
    )
    _emit({"out_dir": out_dir, "repeat": args.repeat, "sort": args.sort, "order": args.order, **meta})


def build_parser():
    parser = argparse.ArgumentParser(prog="kktools", description="Koikatsu card and mod tooling")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("card", help="parse card files")
    p.add_argument("paths", nargs="+")
    p.add_argument("--payload", action="store_true", help="include raw block payloads")
    p.set_defaults(func=cmd_card)

    p = sub.add_parser("mods-index", help="scan mods directory into a guid index")
    p.add_argument("--mods", dest="mods_dir", required=True)
    p.add_argument("--cache", required=True)
    p.add_argument("--out", help="write the guid index JSON (for deps/install)")
    p.set_defaults(func=cmd_mods_index)

    p = sub.add_parser("deps", help="check card mod dependencies")
    p.add_argument("paths", nargs="+")
    p.add_argument("--index", required=True)
    p.set_defaults(func=cmd_deps)

    p = sub.add_parser("verify", help="verify cards and zipmods")
    p.add_argument("paths", nargs="+")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("install", help="install cards and zipmods into a game folder")
    p.add_argument("--game", required=True)
    p.add_argument("--cards", nargs="*", default=[])
    p.add_argument("--zipmods", nargs="*", default=[])
    p.add_argument("--index")
    p.add_argument("--policy", choices=["skip", "overwrite", "keep-both"], default="skip")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("unpack", help="extract an archive")
    p.add_argument("archive")
    p.add_argument("--dest", required=True)
    p.set_defaults(func=cmd_unpack)

    p = sub.add_parser("benchmark", help="benchmark card commands against a card library")
    p.add_argument("--game", default=None, help="game root (default: the installed KKS BetterRepack folder)")
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--limit", type=int, default=0, help="only the first N cards of each kind")
    p.add_argument("--sort", choices=["score", "total", "ms_per_mb", "size"], default="score")
    p.add_argument("--order", choices=["asc", "desc"], default="asc")
    p.add_argument("--out-dir", default=None)
    p.set_defaults(func=cmd_benchmark)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (OSError, ValueError, RuntimeError) as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
