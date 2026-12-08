"""Download the file behind a search-result link (t.me, BepisDB or KK Archive).

``search`` only discovers links; this module fetches the referenced file with
a failover chain of Telegram mirrors, verifies what it can and writes one file
into the output directory. Unknown hosts are rejected so a pasted URL cannot
turn into an arbitrary request.
"""

import base64
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from . import net

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT_DIR = os.path.join(PROJECT_ROOT, "downloads")

DEFAULT_MIRRORS = ("telegramdownload.org", "tg.i-c-a.su")
ALLOWED_HOSTS = {
    "t.me",
    "telegramdownload.org",
    "tg.i-c-a.su",
    "db.bepis.moe",
    "koikatsucards.com",
}

_TG_URL = re.compile(r"https?://t\.me/(?:s/)?([A-Za-z0-9_]+)/(\d+)")
_BEPIS_URL = re.compile(r"https?://db\.bepis\.moe/([a-z0-9]+)/view/(\d+)")
_KKARCHIVE_URL = re.compile(r"https?://koikatsucards\.com/mod_library/([^/?#]+)")
_KKARCHIVE_TG = re.compile(r"https?://t\.me/(KK_archive_modlibrary|KKDOC)/(\d+)")

_BEPIS_TYPES = {
    "koikatsu": "KK",
    "kkscenes": "KKSCENE",
    "kkclothing": "KKCLOTHING",
    "aishoujo": "AI",
    "aa2": "AA2",
    "honeyselect": "HS",
}

_PROXY = None


class MirrorError(Exception):
    """One mirror failed; the caller tries the next one."""


def _http(url, data=None, headers=None, timeout=90):
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    hdrs.update(headers or {})
    handlers = []
    if _PROXY:
        handlers.append(urllib.request.ProxyHandler({"http": _PROXY, "https": _PROXY}))
    opener = urllib.request.build_opener(*handlers) if handlers else urllib.request.build_opener()
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with opener.open(req, timeout=timeout) as response:
        return response.read(), dict(response.headers)


def _sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _save(data, name, out_dir=None, overwrite=False):
    out_dir = out_dir or DEFAULT_OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    safe = re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "download.bin"
    path = os.path.join(out_dir, safe)
    if os.path.exists(path) and not overwrite:
        raise ValueError("目标文件已存在：%s（加 --overwrite 覆盖）" % path)
    part = path + ".part"
    with open(part, "wb") as handle:
        handle.write(data)
    os.replace(part, path)
    return path


def _tg_download(mirror, url, channel, message_id, timeout):
    return _tg_download_inner(mirror, url, channel, message_id, timeout)


def _tg_download_inner(mirror, url, channel, message_id, timeout):
    try:
        if mirror == "telegramdownload.org":
            body = json.dumps({"url": url, "name": "", "turnstileToken": ""}).encode()
            raw, _ = _http(
                "https://telegramdownload.org/api/file-info",
                data=body,
                headers={"Content-Type": "application/json"},
                timeout=timeout,
            )
            info = json.loads(raw)
            if not info.get("token"):
                raise MirrorError("file-info 未返回 token：%r" % (info,))
            name = info.get("name") or ("%s_%s.bin" % (channel, message_id))
            query = urllib.parse.urlencode({"url": url, "token": info["token"]})
            data, _ = _http("https://telegramdownload.org/api/download?" + query, timeout=timeout)
            size = info.get("size")
            if size and len(data) != size:
                raise MirrorError("大小不符：%s != %s" % (len(data), size))
            return data, name
        if mirror == "tg.i-c-a.su":
            data, headers = _http("https://tg.i-c-a.su/media/%s/%s" % (channel, message_id), timeout=timeout)
            disposition = headers.get("Content-Disposition", "")
            match = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', disposition)
            name = urllib.parse.unquote(match.group(1)) if match else "%s_%s.bin" % (channel, message_id)
            return data, name
        raise MirrorError("未知镜像：%s" % mirror)
    except (urllib.error.HTTPError, urllib.error.URLError, OSError, ValueError) as exc:
        if isinstance(exc, MirrorError):
            raise
        raise MirrorError("%s: %s" % (mirror, exc))


def _from_tg(channel, message_id, out_dir, overwrite, mirrors, timeout):
    url = "https://t.me/%s/%s" % (channel, message_id)
    errors = []
    for mirror in mirrors:
        try:
            data, name = _tg_download(mirror, url, channel, message_id, timeout)
            path = _save(data, name, out_dir, overwrite)
            return {
                "path": path,
                "bytes": len(data),
                "sha256": _sha256_hex(data),
                "mirror": mirror,
                "verified": False,
            }
        except MirrorError as exc:
            errors.append(str(exc))
    raise ValueError("所有镜像都失败：" + "；".join(errors))


def _from_bepis(site, card_id, out_dir, overwrite, timeout):
    code = _BEPIS_TYPES.get(site)
    if not code:
        raise ValueError("不支持的 BepisDB 站点：%s" % site)
    query = urllib.parse.urlencode({"cardType": code, "id": card_id})
    raw, _ = _http("https://db.bepis.moe/api/frontend/card?" + query, timeout=timeout)
    payload = json.loads(raw)
    card = payload.get("data") or {}
    expected = card.get("sha256CardHash") or ""
    stamp = "%s_%s" % (code, str(card_id).zfill(6))
    data, _ = _http("https://db.bepis.moe/card/full/%s.png" % stamp, timeout=timeout)
    actual = _sha256_hex(data)
    verified = False
    if expected:
        try:
            verified = base64.b64decode(expected).hex() == actual
        except (ValueError, TypeError):
            verified = False
    path = _save(data, "%s.png" % stamp, out_dir, overwrite)
    return {
        "path": path,
        "bytes": len(data),
        "sha256": actual,
        "mirror": "bepisdb",
        "verified": verified,
    }


def _from_kkarchive(slug, out_dir, overwrite, mirrors, timeout):
    page = net.fetch_text("https://koikatsucards.com/mod_library/" + slug)
    match = _KKARCHIVE_TG.search(page)
    if not match:
        raise ValueError("页面里没有找到下载链接：%s" % slug)
    return _from_tg(match.group(1), match.group(2), out_dir, overwrite, mirrors, timeout)


def download(url, out_dir=None, overwrite=False, mirror=None, proxy=None, timeout=90):
    """Fetch ``url`` and return ``{path, bytes, sha256, mirror, verified}``."""
    global _PROXY
    _PROXY = proxy
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    if host not in ALLOWED_HOSTS:
        raise ValueError("不支持的域名：%s（支持：%s）" % (host, ", ".join(sorted(ALLOWED_HOSTS))))
    if mirror and mirror not in DEFAULT_MIRRORS:
        raise ValueError("未知镜像：%s（支持：%s）" % (mirror, ", ".join(DEFAULT_MIRRORS)))
    mirrors = [mirror] if mirror else list(DEFAULT_MIRRORS)
    tg = _TG_URL.match(url)
    if tg:
        return _from_tg(tg.group(1), tg.group(2), out_dir, overwrite, mirrors, timeout)
    bepis = _BEPIS_URL.match(url)
    if bepis:
        return _from_bepis(bepis.group(1), bepis.group(2), out_dir, overwrite, timeout)
    archive = _KKARCHIVE_URL.match(url)
    if archive:
        return _from_kkarchive(archive.group(1), out_dir, overwrite, mirrors, timeout)
    raise ValueError("无法识别的链接：%s" % url)
