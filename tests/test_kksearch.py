import json
import os
import tempfile
import unittest
from unittest.mock import patch

from kt import kksearch

KKARCHIVE_PAGE = (
    '<article class="mod-library-item mod-library-item-clickable">'
    '<a class="mod-library-item-link" href="/mod_library/8156-makise-fireflyc1">'
    '<div class="mod-library-item-grid">'
    '<div><span class="eyebrow">Name</span><strong>[Makise]FireflyC1</strong></div>'
    '<div><span class="eyebrow">Version</span><span>1</span></div>'
    '<div><span class="eyebrow">Author</span><span>Makise</span></div>'
    '<div><span class="eyebrow">Guid</span><code>[Makise]FireflyC1</code></div>'
    '<div><span class="eyebrow">File</span><span>[Makise]FireflyC1__9f6d3da0baf6.zipmod</span></div>'
    "</div></a></article>"
)

KKDOC_PAGE = (
    '<div data-post="KKDOC/3249" class="tgme_widget_message_wrap">'
    '<div class="tgme_widget_message_date" datetime="2025-04-12T12:00:00+00:00"><time>Apr 12</time></div>'
    '<div class="tgme_widget_message_document_title accent_color" dir="auto">葛城莉莉婭(patreon shop).zip</div>'
    '<div class="tgme_widget_message_document_extra" dir="auto">180 MB</div></div>'
)

BEPIS_PAGE = json.dumps({
    "type": "success",
    "data": {"cards": [{
        "cardType": "KK",
        "id": 402685,
        "fileSize": 33397215,
        "downloadCount": 668,
        "dateCreatedUtc": "2026-12-01T08:30:34",
        "cardData": {"firstName": "Firefly", "authorHistory": ["Anonymous", "Henime"]},
    }]},
})


class ParseTests(unittest.TestCase):
    def test_parse_mod_library(self):
        results = kksearch.parse_mod_library(KKARCHIVE_PAGE)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "[Makise]FireflyC1")
        self.assertEqual(results[0]["author"], "Makise")
        self.assertEqual(results[0]["guid"], "[Makise]FireflyC1")
        self.assertEqual(results[0]["file"], "[Makise]FireflyC1__9f6d3da0baf6.zipmod")
        self.assertEqual(results[0]["url"], "https://koikatsucards.com/mod_library/8156-makise-fireflyc1")

    def test_parse_tg_document(self):
        results = kksearch.parse_tg_document(KKDOC_PAGE)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "葛城莉莉婭(patreon shop).zip")
        self.assertEqual(results[0]["size"], "180 MB")
        self.assertEqual(results[0]["date"], "2025-04-12")
        self.assertEqual(results[0]["url"], "https://t.me/KKDOC/3249")

    def test_parse_bepisdb(self):
        results = kksearch.parse_bepisdb(BEPIS_PAGE)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Firefly")
        self.assertEqual(results[0]["author"], "Anonymous")
        self.assertEqual(results[0]["card_type"], "KK")
        self.assertEqual(results[0]["downloads"], 668)
        self.assertEqual(results[0]["featured"], False)
        self.assertEqual(results[0]["date"], "2026-12-01")
        self.assertEqual(results[0]["url"], "https://db.bepis.moe/koikatsu/view/402685")


class SearchTests(unittest.TestCase):
    def test_search_filters_source(self):
        with patch.object(kksearch.net, "fetch_text", return_value=KKARCHIVE_PAGE):
            results = kksearch.search("葛城", source="kkarchive")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["source"], "kkarchive")

    def test_search_all_merges(self):
        def fake(url):
            if "mod_library" in url:
                return KKARCHIVE_PAGE
            if "api/frontend" in url:
                return BEPIS_PAGE
            return KKDOC_PAGE

        with patch.object(kksearch.net, "fetch_text", side_effect=fake):
            results = kksearch.search("葛城", source="all")
        self.assertEqual(
            [item["source"] for item in results],
            ["kkarchive", "bepisdb", "kkdoc"],
        )

    def test_empty_query_raises(self):
        with self.assertRaises(ValueError):
            kksearch.search("   ")

    def test_unknown_source_raises(self):
        with self.assertRaises(ValueError):
            kksearch.search("x", source="nope")


class SourcesTests(unittest.TestCase):
    def test_load_sources_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sources.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"demo": {"url": "https://example.com/?q={query}", "parser": "tg_document"}}, handle)
            sources = kksearch.load_sources(path)
        self.assertEqual(sources["demo"]["parser"], "tg_document")

    def test_unknown_parser_raises(self):
        sources = {"bad": {"url": "https://example.com/?q={query}", "parser": "missing"}}
        with patch.object(kksearch, "load_sources", return_value=sources):
            with self.assertRaises(ValueError):
                kksearch.search("x", source="bad")

    def test_disabled_source_is_skipped(self):
        sources = {"off": {"url": "https://example.com/?q={query}", "parser": "mod_library", "enabled": False}}
        with patch.object(kksearch, "load_sources", return_value=sources):
            self.assertEqual(kksearch.search("x"), [])


if __name__ == "__main__":
    unittest.main()
