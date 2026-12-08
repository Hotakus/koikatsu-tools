"""Network transport shared by the optional online commands.

The offline core (card/index/verify/install/unpack) never imports this module;
network commands call ``fetch_text`` through it so tests can swap in a fake.
"""

import urllib.request

TIMEOUT = 30
USER_AGENT = "koikatsu-tools"
_PROXY = None


def set_proxy(proxy):
    """Route every later request through this HTTP(S) proxy (None resets)."""
    global _PROXY
    _PROXY = proxy


def fetch_text(url):
    """Return the page body as text; tests replace this function with a fake."""
    handlers = []
    if _PROXY:
        handlers.append(urllib.request.ProxyHandler({"http": _PROXY, "https": _PROXY}))
    opener = urllib.request.build_opener(*handlers) if handlers else urllib.request.build_opener()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with opener.open(request, timeout=TIMEOUT) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, "replace")
