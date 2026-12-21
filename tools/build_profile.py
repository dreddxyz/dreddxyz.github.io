"""Render the two static homepages with public GitHub data. Python 3.10+."""
import argparse
import json
import re
import sys
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from string import Template
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "studio"
PROFILE = "https://github.com/dreddxyz"
HOME = "https://dreddxyz.github.io/"
EMAIL = "dreddxyz@gmail.com"
SLUG = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")
INTRO = {
    "en": "Pick a project. Try the demo, then explore the code.",
    "ru": "Выбери проект, попробуй демо и загляни в код.",
}
# These translations correspond to the exact descriptions in the public repositories.
DESCRIPTIONS = {
    "Find prediction markets alongside public posts on X and preview Jupiter orders on Solana.":
        "Находит рынки прогнозов по постам в X и показывает предварительный расчёт ордера Jupiter в сети Solana.",
    "A secure ETH vault smart contract built with Solidity and Foundry.":
        "Смарт-контракт хранилища ETH на Solidity с тестами на Foundry.",
    "Replay Solana price spikes across DEX pools with source-backed charts.":
        "Воспроизводит скачки цен в DEX-пулах Solana на графиках с проверяемыми источниками.",
}
FEATURED = ("dreddxyz/predict-anywhere", "dreddxyz/wickcheck")
STACK = json.loads((STUDIO / "project-stack.json").read_text(encoding="utf-8"))
DEMOS = {
    # Replay the radar intro even when the visitor has already seen it this session.
    "dreddxyz/predict-anywhere": "https://predict-anywhere.pages.dev/#intro",
    "dreddxyz/wickcheck": HOME + "wickcheck/",
}


def fetch(url):
    request = Request(url, headers={"User-Agent":"dreddxyz-portfolio-build"})
    with urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


class Pins(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        attrs = dict(attrs)
        raw_event = attrs.get("data-hydro-click")
        href = attrs.get("href")
        if not raw_event or not href:
            return
        # A malformed tracking event on one link must not discard the other pins.
        try:
            event = json.loads(raw_event)
        except json.JSONDecodeError:
            return
        payload = event.get("payload") if isinstance(event, dict) else None
        if not isinstance(payload, dict) or payload.get("target") != "PINNED_REPO":
            return
        path = href.lstrip("/")
        if SLUG.fullmatch(path):
            self.urls.append("https://github.com/" + path)


def project_slugs(urls):
    slugs = []
    for url in dict.fromkeys(urls):
        uri = urlparse(url)
        slug = uri.path.strip("/")
        if uri.scheme != "https" or uri.netloc != "github.com" or not SLUG.fullmatch(slug):
            raise ValueError(f"Invalid repository URL: {url}")
        if slug.lower() != "dreddxyz/dreddxyz.github.io":
            slugs.append(slug)
    return slugs


def load_data(config_only):
    slugs = []
    if not config_only:
        try:
            parser = Pins()
            parser.feed(fetch(PROFILE))
            slugs = project_slugs(parser.urls)
            if not slugs:
                raise ValueError("No usable pinned projects found")
        except (OSError, ValueError) as error:
            print(f"Using studio/pins.json ({error})", file=sys.stderr)
    if not slugs:
        urls = json.loads((STUDIO / "pins.json").read_text(encoding="utf-8"))
        slugs = project_slugs(urls)
        if not slugs:
            raise ValueError("No usable projects in studio/pins.json")
    repos = []
    for slug in slugs:
        info = json.loads(fetch("https://api.github.com/repos/" + slug))
        demo = DEMOS.get(slug) or info.get("homepage") or ""
        if urlparse(demo).scheme != "https":
            demo = ""
        repos.append(dict(slug=slug, name=info["name"], url=info["html_url"],
                          description=info["description"] or "", language=info["language"] or "", demo=demo))
    return repos


def project(repo, featured, lang):
    ru = lang == "ru"
    name, url, language = [escape(repo[k], quote=True) for k in ("name", "url", "language")]
    description = repo["description"]
    if ru:
        description = DESCRIPTIONS.get(description, description)
    desc = escape(description)
    dot = f'<span class="lang"><i></i>{language}</span>' if language else ""
    if not featured:
        thumb = {"dreddxyz/secure-vault":"secure-vault", "fiber-doorlist":"fiber-doorlist"}.get(repo["slug"])
        image = f'<img src="/studio/{thumb}.jpg" width="1140" height="690" loading="lazy" alt="">' if thumb else ""
        return f'<li><a class="work-row" href="{url}">{image}<strong>{name}</strong><span>{desc}</span>{dot}<b aria-hidden="true">↗</b></a></li>'
    art = f'<img src="/studio/{name}.jpg" alt="" width="1140" height="690">'
    demo = ""
    destination = url
    cover_label = f"GitHub — {name}"
    if repo["demo"]:
        label = ("Открыть сайт" if ru else "Live site") if repo["demo"] == HOME else ("Демо" if ru else "Live demo")
        destination = escape(repo["demo"], quote=True)
        cover_label = f"{label} — {name}"
        demo = f'<a href="{destination}" aria-label="{cover_label}">{label} <span aria-hidden="true">↗</span></a>'
    return f'''<article class="card"><a class="cover" href="{destination}" aria-label="{cover_label}">{art}</a>
<div class="card-copy">{dot}<h3><a href="{url}">{name}</a></h3><p>{desc}</p>
<div class="links"><a href="{url}" aria-label="GitHub — {name}">GitHub <span aria-hidden="true">↗</span></a>{demo}</div>
<details class="stack"><summary>{"Стек проекта" if ru else "Project stack"}</summary><p>{escape(STACK[repo["slug"]])}</p></details></div></article>'''


def render(lang, repos):
    ru = lang == "ru"
    def t(en, rus):
        return rus if ru else en
    others = ""
    by_slug = {repo["slug"]:repo for repo in repos}
    featured = [by_slug[slug] for slug in FEATURED if slug in by_slug]
    remaining = [repo for repo in repos if repo["slug"] not in FEATURED]
    remaining.append(dict(slug="fiber-doorlist", name="Fiber Doorlist", url=HOME+"fiber-doorlist/",
                          language="CKB Fiber", description=t("Issue a workshop pass after a Fiber invoice is paid. A repeat scan shows when the guest first entered.",
                          "После оплаты счёта Fiber гость получает билет. При повторном сканировании видно время первого входа.")))
    if remaining:
        rows = "".join(project(repo, False, lang) for repo in remaining)
        others = f'<section class="other"><h2>{t("Other Works","Другие работы")}</h2><ul>{rows}</ul></section>'
    alt_lang = "en" if ru else "ru"
    author = t("Artyom Gasretov", "Артём Гасретов")
    values = dict(lang=lang, url=HOME + ("ru/" if ru else ""), home="/ru/" if ru else "/",
                  author=author, locale=t("en_US", "ru_RU"),
                  description=t("Python, Node.js and SQL. Try the live demos, explore the code and download my résumé.",
                                "Python, Node.js и SQL. Проекты с демо и исходным кодом, резюме и контакты."),
                  card=HOME + "studio/share-card.png",
                  card_alt=author + t(" — Backend Developer. Python, Node.js and SQL.",
                                      " — бэкенд-разработчик. Python, Node.js и SQL."),
                  alternate="/" if ru else "/ru/", altlang=alt_lang, switch=alt_lang.upper(),
                  skip=t("Skip to content","К содержанию"), nav=t("Navigation","Навигация"), work=t("Projects","Проекты"),
                  resume=t("Résumé","Резюме"), pdf="/resume.pdf" if ru else "/resume-en.pdf",
                  contact=t("Contact","Контакты"), role="Backend Developer",
                  intro=escape(INTRO[lang], quote=True), linked=t("View projects","Смотреть проекты"),
                  featured=t("Featured Projects","Избранные проекты"), pinned=t("Pinned on GitHub","Закреплено в GitHub"),
                  cards="".join(project(repo, True, lang) for repo in featured), others=others,
                  bottom=t("Get in touch","Связаться"),
                  email=escape(EMAIL, quote=True),
                  gmail=escape("https://mail.google.com/mail/?" + urlencode(dict(view="cm", fs=1, to=EMAIL))),
                  compose=t("Write in Gmail", "Написать в Gmail"),
                  mail_app=t("Open mail app", "Открыть в приложении"),
                  copy=t("Copy email", "Скопировать"),
                  copied=t("Email copied", "Адрес скопирован"),
                  manual=t("Select and copy the address", "Скопируй адрес вручную"))
    return Template((STUDIO / "home.template").read_text(encoding="utf-8")).substitute(values)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--config", action="store_true", help="Use studio/pins.json for the repository order")
    args = cli.parse_args()
    repos = load_data(args.config)
    for lang, path in [("en",ROOT / "index.html"), ("ru",ROOT / "ru/index.html")]:
        path.write_text(render(lang,repos),encoding="utf-8",newline="\n")
    print("Built both homepages:", ", ".join(r["slug"] for r in repos))
