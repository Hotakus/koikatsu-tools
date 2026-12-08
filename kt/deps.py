"""Card dependency checks: card ModIDs against the installed zipmod index."""

from .card import read_card


def check_mod_ids(mod_ids, index):
    """Split ``mod_ids`` into present and missing lists."""
    present = [mod for mod in mod_ids if mod in index]
    missing = [mod for mod in mod_ids if mod not in index]
    return {"present": present, "missing": missing}


def check_card(path, index):
    card = read_card(path)
    result = check_mod_ids(card["mod_ids"], index)
    return {
        "path": path,
        "name": card.get("name"),
        "total": len(card["mod_ids"]),
        "present": result["present"],
        "missing": result["missing"],
    }


def check_cards(paths, index):
    reports = [check_card(path, index) for path in paths]
    return {
        "cards": reports,
        "ok": all(not report["missing"] for report in reports),
    }
