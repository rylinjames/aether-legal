from pathlib import Path
import unittest

from check_site import check_site


class SiteChecks(unittest.TestCase):
    def test_seeded_fixture_fails(self):
        fixture = Path(__file__).with_name("fixtures") / "banned-copy.html"
        pages = {"index.html": fixture.read_text(encoding="utf-8"), "support.html": "<h1>Support</h1>"}
        errors = check_site(pages, lambda path: False, {})
        self.assertIn("index.html: banned copy: Free trial", errors)
        self.assertIn("index.html: banned copy: offline", errors)
        self.assertIn("index.html: missing fragment: #missing", errors)
        self.assertIn("index.html: broken link: missing.html", errors)
        self.assertEqual(len(errors), 4)

    def test_allowlist_matches_exact_phrase_on_the_named_page_only(self):
        pages = {
            "index.html": "<p>Data is stored locally in this example. Use the local database.</p>",
            "support.html": '<p>stored locally</p><p>local resources</p>',
        }
        self.assertEqual(
            check_site(pages, lambda path: False, {"index.html": ["local database"]}),
            ["support.html: banned copy: local"],
        )

    def test_bare_destination_is_not_assumed_to_exist(self):
        pages = {
            "index.html": '<a href="https://joindelia.com/support">Support</a>',
            "support.html": '<h1>Support</h1>',
        }
        self.assertEqual(
            check_site(pages, lambda path: False, {}),
            ["index.html: broken link: https://joindelia.com/support"],
        )

    def test_external_links_and_cache_keys_do_not_require_network(self):
        pages = {
            "index.html": '<a href="https://example.com/missing">Help</a><img src="icon.png?v=1" alt="">',
            "support.html": '<a href="index.html#top">Home</a>',
        }
        pages["index.html"] += '<h1 id="top">Welcome</h1>'
        self.assertEqual(check_site(pages, lambda path: path == "icon.png", {}), [])
