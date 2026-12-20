"""Offline checks for GitHub pins, project links and contact options."""
import json
import unittest
from html import unescape
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from tools import build_profile as profile


def metadata(url):
    name = url.rsplit("/", 1)[-1]
    return json.dumps({
        "name": name, "html_url": f"https://github.com/dreddxyz/{name}",
        "homepage": "https://old.example.com/", "description": "", "language": "",
    })


def pin(slug):
    event = json.dumps({"payload": {"target": "PINNED_REPO"}})
    return f"""<a href="/{slug}" data-hydro-click='{event}'></a>"""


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

    def test_only_portfolio_pin_restores_both_featured_demos(self):
        def fetch(url):
            return pin("DreddXYZ/dreddxyz.github.io") if url == profile.PROFILE else metadata(url)

        with patch.object(profile, "fetch", side_effect=fetch), patch("sys.stderr"):
            repos = profile.load_data(config_only=False)
            self.assertEqual(repos, profile.load_data(config_only=True))
        for lang in ("en", "ru"):
            page = profile.render(lang, repos)
            for demo in profile.DEMOS.values():
                self.assertIn(f'href="{demo}"', page)

    def test_portfolio_pin_does_not_replace_other_live_pins(self):
        def fetch(url):
            if url == profile.PROFILE:
                return pin("dreddxyz/dreddxyz.github.io") + pin("dreddxyz/wickcheck")
            return metadata(url)

        with patch.object(profile, "fetch", side_effect=fetch):
            repos = profile.load_data(config_only=False)
        self.assertEqual([repo["slug"] for repo in repos], ["dreddxyz/wickcheck"])

    def test_unusable_config_stops_the_build(self):
        config = json.dumps(["https://github.com/dreddxyz/dreddxyz.github.io"])
        with patch.object(profile.Path, "read_text", return_value=config), patch.object(profile, "fetch") as fetch:
            with self.assertRaisesRegex(ValueError, "studio/pins.json"):
                profile.load_data(config_only=True)
            fetch.assert_not_called()


class ContactTest(unittest.TestCase):
    def test_both_contact_links_use_the_visible_address(self):
        for lang, label in (("en", "Copy email"), ("ru", "Скопировать")):
            with self.subTest(lang=lang):
                page = profile.render(lang, [])
                link = page.split('class="email" href="', 1)[1].split('"', 1)[0]
                compose = urlparse(unescape(link))
                self.assertEqual((compose.scheme, compose.netloc), ("https", "mail.google.com"))
                self.assertEqual(parse_qs(compose.query)["view"], ["cm"])
                self.assertEqual(parse_qs(compose.query)["to"], ["dreddxyz@gmail.com"])
                self.assertIn('id="email-address">dreddxyz@gmail.com</span>', page)
                self.assertIn('href="mailto:dreddxyz@gmail.com"', page)
                self.assertIn(f'>{label}</button>', page)
                self.assertIn('src="/studio/contact.js"', page)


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
