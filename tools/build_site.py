"""Builds the static pages: /calendar/, /events/<slug>/ (from the calendar), site/content/*.html (hand-written), the
event cards on the home page, data/schedule.json (read by other tools) and sitemap.xml.

Reads site/data/calendar.json (written by tools/sync_calendar.py) and the header/footer of
site/index.html. Run after every sync_calendar.py run (cron).
Everything under site/calendar/, site/events/ and sitemap.xml is GENERATED: do not edit by hand.
Env: SITE_URL (e.g. https://example.ru) enables canonical links, og:url/og:image (also on the home page, between <!--URL--> markers) and sitemap.xml.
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
DEFAULT_PLACE = "Химки, ул. Кирова, 10с1, 2\u00a0этаж"  # no-break space: "2" never ends a line alone
ROUTINE = {"воскресное богослужение", "богослужение", "второе воскресное богослужение", "молитвенное служение", "молитва"}
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MONTHS_NOM = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
WD_SHORT = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
EVENT_COLORS = ["c-yellow", "c-teal", "c-orange"]  # black text on all three; never white cards
HOME_EVENTS = 4
# Temporary hold while legal questions are open: no /donate/ page, no request forms. To restore: set both to True
# (and bring back the home page / nav / footer markup with `git revert` of the commit "hide donations and feedback forms").
SHOW_DONATE = False
SHOW_FORMS = False
EVENTS_EMPTY = "Ближайших встреч пока нет в календаре. Воскресное служение в 11:00 проходит каждую неделю."
ROUTE_URL = "https://yandex.ru/maps/?text=%D0%A5%D0%B8%D0%BC%D0%BA%D0%B8%2C%20%D1%83%D0%BB.%20%D0%9A%D0%B8%D1%80%D0%BE%D0%B2%D0%B0%2C%2010%D1%811"
# fills the left column of the calendar; same facts as the home page (time, address, phone), nothing new
VISIT_CARD = ('<div class="visit-card s-yellow"><p class="eyebrow">Каждую неделю</p>'
              '<p class="visit-when">Воскресенье, 11:00</p><p>Воскресное служение. Молитвенный вечер — раз в две недели по четвергам, в 19:30.</p>'
              '<p class="visit-addr">Химки, ул. Кирова, 10с1, 2&nbsp;этаж</p><p>Записываться не нужно.</p>'
              f'<div class="actions"><a class="btn small" href="{ROUTE_URL}" rel="noopener">Маршрут</a>'
              '<a class="textlink" href="tel:+79264848499">Церковь: +7&nbsp;(926)&nbsp;484-84-99</a></div></div>')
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


def mark_current(header, path):
    """aria-current="page" on the header links of the current section; event pages belong to the calendar."""
    section = "/calendar/" if path.startswith("/events/") else path
    return header.replace(f'href="{section}"', f'href="{section}" aria-current="page"')


OG_IMAGE = "/assets/hero-live.jpg"  # 1600x900, the hero poster


def url_tags(path):
    """Tags that need the absolute address: empty until SITE_URL (the domain) is known."""
    if not SITE_URL:
        return ""
    url = esc(SITE_URL + path)
    return (f'<link rel="canonical" href="{url}">\n<meta property="og:url" content="{url}">\n'
            f'<meta property="og:image" content="{esc(SITE_URL + OG_IMAGE)}">\n')


def og_tags(title, description):
    """Link preview in messengers (Telegram, VK, WhatsApp) for inner pages; the home page has its own in index.html."""
    return ('<meta property="og:type" content="website">\n<meta property="og:locale" content="ru_RU">\n'
            '<meta property="og:site_name" content="«Слово жизни» Химки">\n'
            f'<meta property="og:title" content="{esc(title)}">\n<meta property="og:description" content="{esc(description)}">\n')


def shell(title, description, content, header, footer, path, extra_head=""):
    header = mark_current(header, path)
    canon = og_tags(title, description) + url_tags(path)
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
<main id="main" tabindex="-1">
{content}
</main>
{footer}
<script src="/app.js" defer></script>
</body>
</html>
"""


def calendar_row(e, color):
    d = d_of(e)
    t = f"{e['time']}–{e['end']}" if e["time"] and e["end"] else (e["time"] or "весь день")
    title = f'<a href="/events/{e["slug"]}/">{esc(e["title"])}</a>' if e["slug"] else esc(e["title"])
    sub = " · ".join(x for x in (e["note"], e["place"]) if x)
    sub_html = f'<p class="cal-sub">{esc(sub)}</p>' if sub else ""
    if not e["time"]:  # all-day label (Адвент, Рождество): a tag row without a big date block
        return f'<article class="cal-row cal-label"><p class="tag">{d.day} {MONTHS[d.month - 1]} · {esc(e["title"])}</p>{sub_html}</article>'
    return (f'<article class="cal-row"><div class="cal-date {color}"><span class="d">{d.day}</span><span class="w">{WD_SHORT[d.weekday()]}</span></div>'
            f'<div class="cal-main"><p class="cal-time">{esc(t)}</p><h3>{title}</h3>{sub_html}</div></article>')


def calendar_page(events):
    parts = ['<section class="block"><div class="wrap split">', '<header><p class="eyebrow">Что и когда</p>', '<h1 class="page-title">Календарь</h1>',
             '<p class="lede">Воскресные служения, молитвенные вечера и события церкви «Слово жизни» Химки. Вход свободный, если не сказано иначе.</p>',
             VISIT_CARD,
             '<p class="cal-foot">Жёлтый квадрат — день и время встречи. В рамке — отметки церковного календаря.<br>'
             'Воскресное служение можно смотреть онлайн на YouTube и ВКонтакте.</p></header><div>']
    month = None
    for e in events:
        d = d_of(e)
        if (d.year, d.month) != month:
            month = (d.year, d.month)
            parts.append(f'<h2 class="cal-month">{MONTHS_NOM[d.month - 1]} {d.year}</h2>')
        parts.append(calendar_row(e, EVENT_COLORS[0]))  # one colour: the rotation meant nothing and read as a legend
    if not events:
        parts.append("<p>Ближайших событий пока нет. Загляните позже или напишите нам.</p>")
    parts.append("</div></div></section>")
    return "\n".join(parts)


def event_page(e, color=EVENT_COLORS[0]):
    place = e["place"] or DEFAULT_PLACE
    paras = "".join(f"<p>{esc(p)}</p>" for p in e["description"].split("\n") if p.strip())
    note = f'<p class="meta">{esc(e["note"])}</p>' if e["note"] else ""
    d = d_of(e)
    return f"""<section class="block"><div class="wrap split">
<div>
<p class="eyebrow"><a href="/calendar/"><span aria-hidden="true">←</span> Календарь</a></p>
<h1 class="page-title">{esc(e["title"])}</h1>
{note}<dl class="facts"><dt>Когда</dt><dd>{esc(when(e))}</dd><dt>Где</dt><dd>{esc(place)}</dd></dl>
{paras}
<div class="actions"><a class="textlink" href="/calendar/">Смотреть события <span aria-hidden="true">→</span></a></div>
</div>
<div class="date-panel {color}" aria-hidden="true"><span>{d.day}</span><span>{MONTHS[d.month - 1][:3]}</span><small>{esc(WEEKDAYS[d.weekday()])}{", " + esc(e["time"]) if e["time"] else ""}</small></div>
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


def events_block(events):
    """Home page cards: the next HOME_EVENTS events that have their own page (whole card is the link).
    The first (featured) card gets a tag pill so its tall top is not empty."""
    out = []
    for i, e in enumerate([x for x in events if x["slug"]][:HOME_EVENTS]):
        d = d_of(e)
        tag = '<p class="ev-tag">Ближайшее</p>' if i == 0 else ""
        out.append(
            f'<article class="ev {EVENT_COLORS[i % len(EVENT_COLORS)]}">{tag}<p class="ev-date">{human_date(d)}</p>'
            f'<p class="ev-meta">{esc(WEEKDAYS[d.weekday()])}{", " + esc(e["time"]) if e["time"] else ""}</p>'
            f'<h3><a class="ev-link" href="/events/{e["slug"]}/">{esc(e["title"])}</a></h3><span class="ev-go" aria-hidden="true">→</span></article>')
    return "\n        ".join(out) or f'<p class="ev-empty">{esc(EVENTS_EMPTY)}</p>'


FORM_TMPL = """<section id="request" class="block s-orange"><div class="wrap form-grid">
<div><p class="eyebrow">Напишите нам</p><h2 id="request-title">{title}</h2><p class="lede">{intro}</p></div>
<div class="form-card"><form id="request-form" novalidate aria-labelledby="request-title">
<p class="req-note">* — обязательное поле</p>
<input type="hidden" name="kind" value="{kind}">
<label class="field"><span>Как вас зовут? <i aria-hidden="true">*</i></span><input name="name" maxlength="80" required autocomplete="name"></label>
<label class="field"><span>Телефон или Telegram <i aria-hidden="true">*</i></span><input name="contact" maxlength="80" required inputmode="text"></label>
{message}<div class="hp" aria-hidden="true" inert><label>Не заполняйте это поле<input name="website" tabindex="-1" autocomplete="off"></label></div>
<label class="check"><input type="checkbox" name="consent" required><span>Даю согласие на обработку персональных данных <i aria-hidden="true">*</i></span></label>
<button class="btn" type="submit">Написать нам</button>
<p id="form-status" role="status"></p>
</form></div></div></section>"""
MESSAGE_FIELD = '<label class="field">О чём помолиться (по желанию)<textarea name="message" maxlength="500" rows="3"></textarea></label>\n'
FORM_MARK = re.compile(r"<!--form: (?P<kind>[a-z-]+) \| (?P<title>.*?) \| (?P<intro>.*?)-->")


def with_form(body):
    """Replaces <!--form: kind | title | intro--> with the inline request form (kind is fixed, no chips).
    Only prayer requests get a free-text field; everyone else leaves just a name and a contact."""
    if not SHOW_FORMS:
        return FORM_MARK.sub("", body)
    return FORM_MARK.sub(lambda m: FORM_TMPL.format(**m.groupdict(), message=MESSAGE_FIELD if m["kind"] == "prayer" else ""), body)


def content_pages():
    """Hand-written pages from site/content/<slug>.html: (slug, title, description, body)."""
    folder = os.path.join(SITE, "content")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not name.endswith(".html") or (name == "donate.html" and not SHOW_DONATE):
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
    header = (header.replace('href="#top" aria-label="Слово жизни Химки — в начало страницы"', 'href="/" aria-label="Слово жизни Химки — на главную"')
              .replace('href="#', 'href="/#').replace('src="assets', 'src="/assets'))

    if not SHOW_DONATE:  # a page built earlier must not stay live while donations are on hold
        shutil.rmtree(os.path.join(SITE, "donate"), ignore_errors=True)
    shutil.rmtree(os.path.join(SITE, "events"), ignore_errors=True)  # generated only: stale event pages must disappear
    write("calendar/index.html", shell("Календарь событий — церковь «Слово жизни» Химки",
          "Расписание богослужений и событий церкви «Слово жизни» Химки на ближайшие месяцы.", calendar_page(events), header, footer, "/calendar/"))
    pages = ["/", "/calendar/"]
    for i, e in enumerate(x for x in events if x["slug"]):
        path = f"/events/{e['slug']}/"
        pages.append(path)
        write(path.strip("/") + "/index.html", shell(f"{e['title']} — {human_date(d_of(e))}, церковь «Слово жизни» Химки",
              f"{e['title']}, {when(e)}. {e['place'] or DEFAULT_PLACE}.", event_page(e, EVENT_COLORS[i % len(EVENT_COLORS)]), header, footer, path, event_jsonld(e)))

    for slug, title, desc, body in content_pages():
        pages.append(f"/{slug}/")
        write(f"{slug}/index.html", shell(title, desc, body, header, footer, f"/{slug}/"))

    block = events_block(events)
    new_home = re.sub(r"<!--EVENTS-->.*?<!--/EVENTS-->", lambda m: f"<!--EVENTS-->\n        {block}\n        <!--/EVENTS-->", home, flags=re.S)
    new_home = re.sub(r"<!--URL-->.*?<!--/URL-->", lambda m: f"<!--URL-->\n{url_tags('/')}<!--/URL-->", new_home, flags=re.S)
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
