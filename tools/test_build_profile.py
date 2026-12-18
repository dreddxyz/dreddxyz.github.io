"""Offline checks for GitHub pins and the links to featured projects."""
import json
import unittest
from unittest.mock import patch

from tools import build_profile as profile


def metadata(url):
    name = url.rsplit("/", 1)[-1]
    return json.dumps({
        "name": name, "html_url": f"https://github.com/dreddxyz/{name}",
        "homepage": "https://old.example.com/", "description": "", "language": "",
    })


class PinsTest(unittest.TestCase):
    def test_bad_links_do_not_interrupt_profile_order(self):
        pinned = """data-hydro-click='{"payload":{"target":"PINNED_REPO"}}'"""
        for bad_link in (
            '<a href="/org/bad" data-hydro-click="{broken">',
            '<a href="/org/bad" data-hydro-click="[]">',
            """<a href="/org/bad" data-hydro-click='{"payload":null}'>""",
            """<a href="/org/bad" data-hydro-click='{"payload":[]}'>""",
            """<a href="/org/bad" data-hydro-click='{"payload":{"target":"OTHER"}}'>""",
            f'<a href {pinned}>',
        ):
            with self.subTest(link=bad_link):
                parser = profile.Pins()
                parser.feed(f'<a href="/org/second" {pinned}></a>{bad_link}</a>'
                            f'<a href="/org/first" {pinned}></a>')
                self.assertEqual(parser.urls, [
                    "https://github.com/org/second", "https://github.com/org/first",
                ])

    def test_no_usable_pins_falls_back_to_config(self):
        def fetch(url):
            if url == profile.PROFILE:
                return """<a href="/org/bad" data-hydro-click='{"payload":null}'></a>"""
            return metadata(url)

        with patch.object(profile, "fetch", side_effect=fetch), patch("sys.stderr"):
            expected = profile.load_data(config_only=True)
            self.assertTrue(expected)
            self.assertEqual(profile.load_data(config_only=False), expected)


class FeaturedLinksTest(unittest.TestCase):
    def test_demo_and_source_links_stay_distinct_in_both_languages(self):
        with patch.object(profile, "fetch", side_effect=metadata):
            repos = profile.load_data(config_only=True)

        for lang, label in (("en", "Live demo"), ("ru", "Демо")):
            page = profile.render(lang, repos)
            for name, demo in (("predict-anywhere", "https://predict-anywhere.pages.dev/#intro"),
                               ("wickcheck", "https://dreddxyz.github.io/wickcheck/")):
                with self.subTest(lang=lang, project=name):
                    source = f"https://github.com/dreddxyz/{name}"
                    self.assertEqual(page.count(f'href="{demo}" aria-label="{label} — {name}"'), 2)
                    self.assertIn(f'href="{source}" aria-label="GitHub — {name}"', page)
                    self.assertIn(f'<h3><a href="{source}">{name}</a></h3>', page)
