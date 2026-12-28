"""Offline checks for GitHub pins, project links, contact options and link previews."""
import json
import struct
import unittest
from html import unescape
from html.parser import HTMLParser
from unittest.mock import call, patch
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

    def test_only_portfolio_or_unlisted_pins_restore_both_featured_demos(self):
        for slug in ("DreddXYZ/dreddxyz.github.io", "org/extra"):
            def fetch(url):
                return pin(slug) if url == profile.PROFILE else metadata(url)

            with (
                self.subTest(slug=slug),
                patch.object(profile, "fetch", side_effect=fetch) as requests,
                patch("sys.stderr"),
            ):
                repos = profile.load_data(config_only=False)
                self.assertEqual(repos, profile.load_data(config_only=True))
                self.assertNotIn(call("https://api.github.com/repos/" + slug), requests.call_args_list)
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

    def test_mixed_pins_fetch_each_approved_project_once_in_profile_order(self):
        pins = ("DreddXYZ/WickCheck", "org/extra", "dreddxyz/secure-vault", "dreddxyz/wickcheck")

        def fetch(url):
            return "".join(map(pin, pins)) if url == profile.PROFILE else metadata(url)

        with patch.object(profile, "fetch", side_effect=fetch) as requests:
            repos = profile.load_data(config_only=False)
        expected = ["dreddxyz/wickcheck", "dreddxyz/secure-vault"]
        self.assertEqual([repo["slug"] for repo in repos], expected)
        self.assertEqual(requests.call_args_list, [call(profile.PROFILE)] + [
            call("https://api.github.com/repos/" + slug) for slug in expected
        ])

    def test_unusable_config_stops_the_build(self):
        config = json.dumps(["https://github.com/dreddxyz/dreddxyz.github.io", "https://github.com/org/extra"])
        with (
            patch.object(profile.Path, "read_text", return_value=config),
            patch.object(profile, "fetch", side_effect=metadata) as fetch,
        ):
            with self.assertRaisesRegex(ValueError, "studio/pins.json"):
                profile.load_data(config_only=True)
            fetch.assert_not_called()


class PageMetadata(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and "content" in attrs:
            self.tags[attrs.get("property") or attrs.get("name")] = attrs["content"]


class SharePreviewTest(unittest.TestCase):
    def test_localized_previews_point_to_the_shipped_card(self):
        card = "studio/share-card.png"
        with (profile.ROOT / card).open("rb") as image:
            self.assertEqual(image.read(8), b"\x89PNG\r\n\x1a\n")
            image.seek(16)
            self.assertEqual(struct.unpack(">II", image.read(8)), (1200, 630))

        for lang, path, author in (("en", "", "Artyom Gasretov"), ("ru", "ru/", "Артём Гасретов")):
            with self.subTest(lang=lang):
                tags = PageMetadata(profile.render(lang, [])).tags
                published = profile.ROOT / path / "index.html"
                self.assertEqual(PageMetadata(published.read_text(encoding="utf-8")).tags, tags)
                self.assertEqual(tags["og:url"], profile.HOME + path)
                self.assertIn(author, tags["og:title"])
                self.assertIn("резюме" if lang == "ru" else "résumé", tags["og:description"])
                self.assertEqual(tags["twitter:card"], "summary_large_image")
                self.assertEqual(tags["og:image"], profile.HOME + card)
                self.assertEqual((tags["og:image:width"], tags["og:image:height"]), ("1200", "630"))
                self.assertEqual(tags["twitter:image"], tags["og:image"])
                self.assertEqual(tags["twitter:image:alt"], tags["og:image:alt"])
                self.assertIn(author, tags["og:image:alt"])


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
    def test_project_links_work_on_both_generated_and_published_pages(self):
        with patch.object(profile, "fetch", side_effect=metadata):
            repos = profile.load_data(config_only=True)
        for lang, path in (("en", "index.html"), ("ru", "ru/index.html")):
            pages = {
                "generated": profile.render(lang, repos),
                "published": (profile.ROOT / path).read_text(encoding="utf-8"),
            }
            for source, page in pages.items():
                for anchor in ("predict-anywhere", "wickcheck", "secure-vault", "fiber-doorlist"):
                    with self.subTest(lang=lang, source=source, anchor=anchor):
                        self.assertEqual(page.count(f'id="{anchor}"'), 1)

    def test_demo_and_source_links_stay_distinct_in_both_languages(self):
        with patch.object(profile, "fetch", side_effect=metadata):
            repos = profile.load_data(config_only=True)

        for lang, label in (("en", "Live demo"), ("ru", "Демо")):
            page = profile.render(lang, repos)
            for name, title, demo in (("predict-anywhere", "Predict Anywhere", "https://predict-anywhere.pages.dev/#intro"),
                                      ("wickcheck", "WickCheck", "https://dreddxyz.github.io/wickcheck/")):
                with self.subTest(lang=lang, project=name):
                    source = f"https://github.com/dreddxyz/{name}"
                    self.assertEqual(page.count(f'href="{demo}" aria-label="{label} — {title}"'), 2)
                    self.assertIn(f'href="{source}" aria-label="GitHub — {title}"', page)
                    self.assertIn(f'<h3><a href="{source}">{title}</a></h3>', page)
                    self.assertIn(f'src="/studio/{name}.jpg"', page)

    def test_curated_names_and_clips_survive_metadata_changes(self):
        with patch.object(profile, "fetch", side_effect=metadata):
            repos = profile.load_data(config_only=True)
        for repo in repos:
            repo.update(name="wrong-name", language="HTML", description="stale copy")
        for lang, heading in (("en", "What I can build"), ("ru", "Чем могу помочь")):
            page = profile.render(lang, repos)
            self.assertNotIn("wrong-name", page)
            self.assertNotIn("stale copy", page)
            self.assertIn("Secure Vault", page)
            self.assertIn("Solidity · Foundry", page)
            self.assertIn(heading, page)
            self.assertEqual(page.count("data-caption="), 4)
            self.assertEqual(page.count('<dialog id="preview"'), 1)
            for item in profile.PROJECTS.values():
                media = "previews/demos/" + item["media"]
                self.assertIn(f'href="/{media}.mp4"', page)
                for ext in (".mp4", ".webp"):
                    self.assertGreater((profile.ROOT / (media + ext)).stat().st_size, 1024)

    def test_unreviewed_pins_are_not_published(self):
        repo = dict(slug="org/extra", name="Unlisted project", language="Python",
                    description="Unreviewed", url="https://github.com/org/extra")
        for lang in ("en", "ru"):
            page = profile.render(lang, [repo])
            self.assertNotIn(repo["url"], page)
            self.assertNotIn(repo["name"], page)
            self.assertNotIn(repo["description"], page)
