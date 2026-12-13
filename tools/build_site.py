"""Builds the static pages: /calendar/, /events/<slug>/ (from the calendar), site/content/*.html (hand-written), the
event slides on the home page, data/schedule.json (day strip) and sitemap.xml.

Reads site/data/calendar.json (written by tools/sync_calendar.py) and the header/footer of
site/index.html. Run after every sync_calendar.py run (cron).
Everything under site/calendar/, site/events/ and sitemap.xml is GENERATED: do not edit by hand.
Env: SITE_URL (e.g. https://example.ru) enables canonical links and sitemap.xml.
"""
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
from zoneinfo import ZoneInfo

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
TZ = ZoneInfo("Europe/Moscow")
DEFAULT_PLACE = "Химки, ул. Кирова, 10с1, 2 этаж"
ROUTINE = {"воскресное богослужение", "богослужение", "второе воскресное богослужение", "молитвенное служение", "молитва"}
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MONTHS_NOM = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
WD_SHORT = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
POSTER_COLORS = ["c-orange", "c-teal", "c-white"]
TRANSLIT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя", ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "h", "ts", "ch", "sh", "sch", "", "y", "", "e", "yu", "ya"]))

esc = lambda s: html.escape(s, quote=True)


def slugify(title):
    s = "".join(TRANSLIT.get(c, c) for c in title.lower())
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "event"


def d_of(e):
    return dt.date.fromisoformat(e["date"])


def human_date(d):
    return f"{d.day} {MONTHS[d.month - 1]}"


def when(e):
    d = d_of(e)
    t = f"{e['time']}–{e['end']}" if e["time"] and e["end"] else e["time"]
    return f"{WEEKDAYS[d.weekday()].capitalize()}, {human_date(d)}" + (f", {t}" if t else "")


def is_routine(e):
    # no own page: weekly services, and all-day labels without details (e.g. "3 Адвент")
    return e["title"].lower().strip() in ROUTINE or (not e["time"] and not e["description"])


def assign_slugs(events):
    seen, out = set(), []
    for e in events:
        if is_routine(e):
            out.append({**e, "slug": ""})
            continue
        base = f"{e['date']}-{slugify(e['title'])}"
        slug, n = base, 2
        while slug in seen:
            slug, n = f"{base}-{n}", n + 1
        seen.add(slug)
        out.append({**e, "slug": slug})
    return out


def shell(title, description, content, header, footer, path, extra_head=""):
    canon = f'<link rel="canonical" href="{esc(SITE_URL + path)}">\n' if SITE_URL else ""
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="theme-color" content="#F9B300">
<link rel="icon" href="/assets/logo/sign_black.png">
<link rel="stylesheet" href="/style.css">
{canon}{extra_head}</head>
<body>
<a class="skip" href="#main">Перейти к содержимому</a>
<div id="banner" class="banner" role="status" hidden></div>
{header}
<main id="main">
{content}
</main>
{footer}
<script src="/app.js" defer></script>
</body>
</html>
"""


def calendar_row(e):
    d = d_of(e)
    t = f"{e['time']}–{e['end']}" if e["time"] and e["end"] else (e["time"] or "весь день")
    title = f'<a href="/events/{e["slug"]}/">{esc(e["title"])}</a>' if e["slug"] else esc(e["title"])
    sub = " · ".join(x for x in (e["note"], e["place"]) if x)
    sub_html = f'<p class="cal-sub">{esc(sub)}</p>' if sub else ""
    return (f'<article class="cal-row"><div class="cal-date"><span class="d">{d.day}</span><span class="w">{WD_SHORT[d.weekday()]}</span></div>'
            f'<div class="cal-main"><p class="cal-time">{esc(t)}</p><h3>{title}</h3>{sub_html}</div></article>')


def calendar_page(events):
    parts = ['<section class="block"><div class="wrap">', '<p class="eyebrow">Что и когда</p>', '<h1 class="page-title">Календарь</h1>',
             '<p class="lede">Богослужения, молитвенные служения и события церкви «Слово жизни» Химки. Вход свободный, если не сказано иначе.</p>']
    month = None
    for e in events:
        d = d_of(e)
        if (d.year, d.month) != month:
            month = (d.year, d.month)
            parts.append(f'<h2 class="cal-month">{MONTHS_NOM[d.month - 1]} {d.year}</h2>')
        parts.append(calendar_row(e))
    if not events:
        parts.append("<p>Ближайших событий пока нет. Загляните позже или напишите нам.</p>")
    parts.append('<p class="cal-foot">Воскресное богослужение можно смотреть онлайн на YouTube и ВКонтакте.</p></div></section>')
    return "\n".join(parts)


def event_page(e):
    place = e["place"] or DEFAULT_PLACE
    paras = "".join(f"<p>{esc(p)}</p>" for p in e["description"].split("\n") if p.strip())
    note = f'<p class="meta">{esc(e["note"])}</p>' if e["note"] else ""
    return f"""<section class="block"><div class="wrap narrow">
<p class="eyebrow"><a href="/calendar/">← Календарь</a></p>
<h1 class="page-title">{esc(e["title"])}</h1>
{note}<dl class="facts"><dt>Когда</dt><dd>{esc(when(e))}</dd><dt>Где</dt><dd>{esc(place)}</dd></dl>
{paras}
<div class="actions"><a class="btn" href="/#request">Приду</a><a class="textlink" href="/calendar/">Все события →</a></div>
</div></section>"""


def event_jsonld(e):
    start = e["date"] + ("T" + e["time"] + ":00+03:00" if e["time"] else "")
    data = {"@context": "https://schema.org", "@type": "Event", "name": e["title"], "startDate": start,
            "eventStatus": "https://schema.org/EventScheduled",
            "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
            "location": {"@type": "Place", "name": "Церковь «Слово жизни» Химки", "address": e["place"] or DEFAULT_PLACE}}
    if e["description"]:
        data["description"] = e["description"]
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + "</script>\n"


def slides_block(events):
    """Event posters for the home carousel: the next 4 events that have their own page."""
    out = []
    for i, e in enumerate([x for x in events if x["slug"]][:4]):
        d = d_of(e)
        out.append(
            f'<article class="slide poster-slide {POSTER_COLORS[i % 3]}"><p class="eyebrow">Событие</p><div class="date">{human_date(d)}</div>'
            f'<p class="meta">{esc(WEEKDAYS[d.weekday()])}{", " + esc(e["time"]) if e["time"] else ""}</p>'
            f'<h2><a href="/events/{e["slug"]}/">{esc(e["title"])}</a></h2></article>')
    return "\n          ".join(out)


FORM_TMPL = """<section id="request" class="block orange"><div class="wrap form-grid">
<div><p class="eyebrow">Напишите нам</p><h2 id="request-title">{title}</h2><p class="intro">{intro}</p></div>
<form id="request-form" novalidate aria-labelledby="request-title">
<input type="hidden" name="kind" value="{kind}">
<p class="req-note">Поля со звёздочкой обязательны.</p>
<label class="field"><span>Как вас зовут? <i aria-hidden="true">*</i></span><input name="name" maxlength="80" required autocomplete="name"></label>
<label class="field"><span>Телефон или Telegram <i aria-hidden="true">*</i></span><input name="contact" maxlength="80" required inputmode="text"></label>
<label class="field">Сообщение (по желанию)<textarea name="message" maxlength="500" rows="3"></textarea></label>
<div class="hp" aria-hidden="true" inert><label>Не заполняйте это поле<input name="website" tabindex="-1" autocomplete="off"></label></div>
<label class="check"><input type="checkbox" name="consent" required><span>Даю согласие на обработку персональных данных <i aria-hidden="true">*</i></span></label>
<button class="btn" type="submit">Отправить</button>
<p id="form-status" role="status"></p>
</form></div></section>"""
FORM_MARK = re.compile(r"<!--form: (?P<kind>[a-z-]+) \| (?P<title>.*?) \| (?P<intro>.*?)-->")


def with_form(body):
    """Replaces <!--form: kind | title | intro--> with the inline request form (kind is fixed, no chips)."""
    return FORM_MARK.sub(lambda m: FORM_TMPL.format(**m.groupdict()), body)


def content_pages():
    """Hand-written pages from site/content/<slug>.html: (slug, title, description, body)."""
    folder = os.path.join(SITE, "content")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not name.endswith(".html"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            text = f.read()
        title = re.search(r"<!--title: (.*?)-->", text)
        desc = re.search(r"<!--description: (.*?)-->", text)
        if not title or not desc:
            raise ValueError(f"{name}: needs <!--title: ...--> and <!--description: ...-->")
        yield name[:-5], title.group(1), desc.group(1), with_form(re.sub(r"<!--(title|description): .*?-->\n?", "", text))


def write(path, text):
    full = os.path.join(SITE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(full + ".tmp", full)


def main(today=None):
    today = today or dt.datetime.now(TZ).date()
    with open(os.path.join(SITE, "data", "calendar.json"), encoding="utf-8") as f:
        events = [e for e in json.load(f)["events"] if e["date"] >= today.isoformat()]
    events = assign_slugs(events)
    with open(os.path.join(SITE, "index.html"), encoding="utf-8") as f:
        home = f.read()
    header = re.search(r'<header class="top">.*?</header>', home, re.S).group(0)
    footer = re.search(r"<footer>.*?</footer>", home, re.S).group(0)
    header = header.replace('href="#', 'href="/#').replace('src="assets', 'src="/assets')

    shutil.rmtree(os.path.join(SITE, "events"), ignore_errors=True)  # generated only: stale event pages must disappear
    write("calendar/index.html", shell("Календарь событий — церковь «Слово жизни» Химки",
          "Расписание богослужений и событий церкви «Слово жизни» Химки на ближайшие месяцы.", calendar_page(events), header, footer, "/calendar/"))
    pages = ["/", "/calendar/"]
    for e in (x for x in events if x["slug"]):
        path = f"/events/{e['slug']}/"
        pages.append(path)
        write(path.strip("/") + "/index.html", shell(f"{e['title']} — {human_date(d_of(e))}, церковь «Слово жизни» Химки",
              f"{e['title']}, {when(e)}. {e['place'] or DEFAULT_PLACE}.", event_page(e), header, footer, path, event_jsonld(e)))

    for slug, title, desc, body in content_pages():
        pages.append(f"/{slug}/")
        write(f"{slug}/index.html", shell(title, desc, body, header, footer, f"/{slug}/"))

    block = slides_block(events)
    new_home = re.sub(r"<!--SLIDES-->.*?<!--/SLIDES-->", lambda m: "<!--SLIDES-->\n          " + (block + "\n          " if block else "") + "<!--/SLIDES-->", home, flags=re.S)
    write("data/schedule.json", json.dumps({"events": events}, ensure_ascii=False, indent=1))
    if new_home != home:
        write("index.html", new_home)
    if SITE_URL:
        urls = "".join(f"<url><loc>{esc(SITE_URL + p)}</loc></url>" for p in pages)
        write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    print(f"calendar: {len(events)} events; {len(pages)} pages in total")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError) as e:
        sys.exit(f"build_site: failed, pages left as they were: {e}")
