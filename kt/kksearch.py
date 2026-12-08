"""Search remote mod/card sites configured in ``sources.json``.

Each entry names a URL template (``{query}`` / ``{limit}``) and a parser from
``PARSERS``, so adding a source is a JSON edit; only a new page structure needs
a new parser function.
"""

import html
import json
import os
import re
import urllib.parse

from . import net

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_PATH = os.path.join(PROJECT_ROOT, "sources.json")

_ITEM = re.compile(r'<article class="mod-library-item.*?</article>', re.S)
_NAME = re.compile(r"<strong>(.*?)</strong>", re.S)
_AUTHOR = re.compile(r'<div><span class="eyebrow">Author</span><span>(.*?)</span></div>', re.S)
_GUID = re.compile(r"<code>(.*?)</code>", re.S)
_FILE = re.compile(r'<div><span class="eyebrow">File</span><span>(.*?)</span></div>', re.S)
_DOC_TITLE = re.compile(r'tgme_widget_message_document_title[^>]*>(.*?)</div>', re.S)
_DOC_EXTRA = re.compile(r'tgme_widget_message_document_extra[^>]*>(.*?)</div>', re.S)
_POST = re.compile(r'data-post="KKDOC/(\d+)"')
_DOC_DATE = re.compile(r'datetime="([^"]+)"')


def _text(value):
    value = re.sub(r"<[^>]+>", "", value or "")
    return " ".join(html.unescape(value).split())


def parse_mod_library(page):
    results = []
    for block in _ITEM.findall(page):
        link = re.search(r'href="(/mod_library/[^"]+)"', block)
        name = _NAME.search(block)
        if not (link and name):
            continue
        author = _AUTHOR.search(block)
        guid = _GUID.search(block)
        file_name = _FILE.search(block)
        results.append({
            "title": _text(name.group(1)),
            "author": _text(author.group(1)) if author else "",
            "guid": _text(guid.group(1)) if guid else "",
            "file": _text(file_name.group(1)) if file_name else "",
            "url": "https://koikatsucards.com" + link.group(1),
        })
    return results


def parse_tg_document(page):
    results = []
    for block in re.split(r'(?=data-post="KKDOC/\d+")', page)[1:]:
        post = _POST.search(block)
        if not post:
            continue
        title = _DOC_TITLE.search(block)
        extra = _DOC_EXTRA.search(block)
        date = _DOC_DATE.search(block)
        results.append({
            "title": _text(title.group(1)) if title else _text(block)[:120],
            "size": _text(extra.group(1)) if extra else "",
            "date": (date.group(1) or "")[:10] if date else "",
            "url": "https://t.me/KKDOC/" + post.group(1),
        })
    return results


_BEPIS_SITES = {
    "KK": "koikatsu",
    "KKS": "koikatsu",
    "AI": "aishoujo",
    "HS2": "aishoujo",
    "AA2": "aa2",
    "KKSCENE": "kkscenes",
    "KKCLOTHING": "kkclothing",
}


def parse_bepisdb(page):
    data = json.loads(page)
    results = []
    for card in data.get("data", {}).get("cards") or []:
        info = card.get("cardData") or {}
        authors = info.get("authorHistory") or []
        card_type = card.get("cardType") or ""
        card_id = card.get("id")
        site = _BEPIS_SITES.get(card_type, "koikatsu")
        results.append({
            "title": info.get("firstName") or info.get("name") or "",
            "author": authors[0] if authors else "",
            "card_type": card_type,
            "file_size": card.get("fileSize"),
            "downloads": card.get("downloadCount"),
            "featured": bool(card.get("isFeatured")),
            "date": (card.get("dateCreatedUtc") or "")[:10],
            "url": "https://db.bepis.moe/%s/view/%s" % (site, card_id),
        })
    return results


PARSERS = {
    "mod_library": parse_mod_library,
    "tg_document": parse_tg_document,
    "bepisdb": parse_bepisdb,
}


def load_sources(path=None):
    with open(path or SOURCES_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def search(query, source="all", limit=20, proxy=None):
    query = (query or "").strip()
    if not query:
        raise ValueError("search 需要一个搜索词")
    net.set_proxy(proxy)
    sources = load_sources()
    if source != "all" and source not in sources:
        raise ValueError("未知搜索源 %r；可用：all, %s" % (source, ", ".join(sorted(sources))))
    if source != "all" and sources[source].get("enabled", True) is False:
        raise ValueError("搜索源 %r 已禁用：%s" % (source, sources[source].get("note", "")))
    encoded = urllib.parse.quote(query)
    names = list(sources) if source == "all" else [source]
    results = []
    seen = set()
    for name in names:
        entry = sources[name]
        if entry.get("enabled", True) is False:
            continue
        parser = PARSERS.get(entry.get("parser"))
        if parser is None:
            raise ValueError("搜索源 %r 的 parser 未知：%s" % (name, entry.get("parser")))
        url = entry["url"].format(query=encoded, limit=limit)
        for item in parser(net.fetch_text(url)):
            item = dict(item)
            item["source"] = name
            if item.get("url") in seen:
                continue
            seen.add(item.get("url"))
            results.append(item)
    return results[:limit]
