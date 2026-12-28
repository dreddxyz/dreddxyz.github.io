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
    "en": "I build APIs, Telegram bots and browser extensions that take repetitive work off your hands.",
    "ru": "Разрабатываю API, Telegram-ботов и расширения для браузера. Автоматизирую то, что приходится делать вручную.",
}
SERVICES = {
    "en": [
        ("APIs & integrations", "Send orders from a website to your CRM and keep payment updates in sync, even if a notification arrives twice."),
        ("Telegram bots", "Collect requests, check availability and notify your team when a customer needs a reply."),
        ("Browser extensions", "Add a price check or a one-click export to the page your team already uses."),
    ],
    "ru": [
        ("API и интеграции", "Передам заявки с сайта в CRM и настрою обновление статуса оплаты без дублей при повторных уведомлениях."),
        ("Telegram-боты", "Соберу бота, который принимает заявки, проверяет свободные места и передаёт вопросы менеджеру."),
        ("Расширения браузера", "Добавлю проверку цены или выгрузку данных в таблицу в один клик прямо на рабочей странице."),
    ],
}
PROJECTS = json.loads((STUDIO / "projects.json").read_text(encoding="utf-8"))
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
    # Only projects that can be rendered should count toward a usable pin list.
    approved = {name.lower(): name for name in PROJECTS}
    slugs = []
    for url in urls:
        uri = urlparse(url)
        slug = uri.path.strip("/")
        if uri.scheme != "https" or uri.netloc != "github.com" or not SLUG.fullmatch(slug):
            raise ValueError(f"Invalid repository URL: {url}")
        canonical = approved.get(slug.lower())
        if canonical and canonical not in slugs:
            slugs.append(canonical)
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


def preview_link(info, name, lang, thumb=False):
    ru = lang == "ru"
    media = "/previews/demos/" + info["media"]
    label = "Смотреть видео" if ru else "Watch video"
    caption = escape(info["caption"][int(ru)])
    if thumb:
        content = f'<img src="{media}.webp" width="1280" height="720" loading="lazy" alt="">'
        content += '<span class="play" aria-hidden="true"></span>'
    else:
        content = f'<span class="play" aria-hidden="true"></span>{label}'
    return (f'<a class="{"thumb" if thumb else "watch"}" href="{media}.mp4" '
            f'data-title="{name}" data-caption="{caption}" aria-label="{label} — {name}">{content}</a>')


def project(repo, featured, lang):
    ru = lang == "ru"
    slug = repo["slug"]
    anchor = escape(slug.rsplit("/", 1)[-1])
    info = PROJECTS.get(slug)
    if info:
        name = escape(info.get(f"name_{lang}", info["name"]))
        language = escape(info["tech"])
        desc = escape(info[lang])
    else:
        name, language, desc = (escape(repo[k]) for k in ("name", "language", "description"))
    url = escape(repo.get("url", ""))
    dot = f'<span class="lang"><i></i>{language}</span>' if language else ""
    if not featured:
        image = preview_link(info, name, lang, thumb=True) if info else ""
        demo = escape(info.get("demo", "")) if info else ""
        if demo or url:
            target = f'<a class="work-link" href="{demo or url}">{name} <span aria-hidden="true">↗</span></a>'
        else:
            target = name
        source = f'<a class="source" href="{url}" aria-label="GitHub — {name}">GitHub ↗</a>' if url and demo else ""
        return f'<li class="work-row" id="{anchor}">{image}<div><h3>{target}</h3>{dot}</div><p>{desc}</p>{source}</li>'
    art = f'<img src="/studio/{info["media"]}.jpg" alt="" width="1140" height="690" loading="lazy">'
    demo = ""
    destination = url
    cover_label = f"GitHub — {name}"
    if repo["demo"]:
        label = ("Открыть сайт" if ru else "Live site") if repo["demo"] == HOME else ("Демо" if ru else "Live demo")
        destination = escape(repo["demo"], quote=True)
        cover_label = f"{label} — {name}"
        demo = f'<a href="{destination}" aria-label="{cover_label}">{label} <span aria-hidden="true">↗</span></a>'
    return f'''<article class="card" id="{anchor}"><a class="cover" href="{destination}" aria-label="{cover_label}">{art}</a>
<div class="card-copy">{dot}<h3><a href="{url}">{name}</a></h3><p>{desc}</p>
<div class="links">{preview_link(info, name, lang)}{demo}<a href="{url}" aria-label="GitHub — {name}">GitHub <span aria-hidden="true">↗</span></a></div>
<details class="stack"><summary>{"Стек проекта" if ru else "Project stack"}</summary><p>{escape(STACK[repo["slug"]])}</p></details></div></article>'''


def render(lang, repos):
    ru = lang == "ru"
    def t(en, rus):
        return rus if ru else en
    others = ""
    by_slug = {repo["slug"]:repo for repo in repos}
    featured = [by_slug[slug] for slug in FEATURED if slug in by_slug]
    # A GitHub pin alone is not consent to publish a new project here.
    remaining = [repo for repo in repos if repo["slug"] in PROJECTS and repo["slug"] not in FEATURED]
    remaining.append(dict(slug="fiber-doorlist", url=PROFILE+"/dreddxyz.github.io/tree/main/fiber-doorlist"))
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
                  services=t("Services", "Услуги"), offer=t("What I can build", "Чем могу помочь"),
                  discuss=t("Discuss a project on Telegram", "Обсудить проект в Telegram"),
                  service_list="".join(
                      f'<article><h3>{escape(title)}</h3><p>{escape(body)}</p></article>'
                      for title, body in SERVICES[lang]),
                  close=t("Close video", "Закрыть видео"), open_video=t("Open MP4", "Открыть MP4"),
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
