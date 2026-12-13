"""Turns the published iCloud/Google calendar (iCal) into site/data/calendar.json.

Usage: python3 tools/sync_calendar.py <https-or-webcal-url | file.ics> [out.json]
Run from cron every ~10 minutes on the server.

Privacy: the source calendar mixes public events with private ones (birthdays, internal meetings).
Default is DENY: an event is published only if its title STARTS with a public keyword and contains
no blocked word. See PUBLIC_PREFIXES / BLOCKED_WORDS.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Moscow")
WINDOW_DAYS = 120
MAX_STEPS = 2000
PUBLIC_PREFIXES = (
    "воскресное богослужение", "богослужение", "второе воскресное", "молодежное служение", "молодёжное служение",
    "женское служение", "молитвенное", "молитва", "детское", "курс", "семинар", "новогодняя молитва",
    "пасха", "рождество", "рождественская", "адвент", "зимний ковчег", "ковчег", "евангелизация",
)
BLOCKED_WORDS = ("день рождения", "планерка", "репетиц", "репитиц", "лидерск", "уборка", "внутренн")
ADVENT = re.compile(r"^\d\s+адвент", re.I)


def unfold(text):
    return re.sub(r"\r?\n[ \t]", "", text)


def unescape(v):
    return v.replace("\\n", "\n").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")


def parse_time(value, params):
    """Returns (naive Moscow wall-clock datetime, all_day)."""
    if "VALUE=DATE" in params or re.fullmatch(r"\d{8}", value):
        return dt.datetime.strptime(value[:8], "%Y%m%d"), True
    if value.endswith("Z"):
        utc = dt.datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        return utc.astimezone(TZ).replace(tzinfo=None), False
    naive = dt.datetime.strptime(value, "%Y%m%dT%H%M%S")
    m = re.search(r"TZID=([^;:]+)", params)
    if m and m.group(1) != "Europe/Moscow":
        try:
            naive = naive.replace(tzinfo=ZoneInfo(m.group(1))).astimezone(TZ).replace(tzinfo=None)
        except Exception:
            pass  # unknown zone name: treat as Moscow
    return naive, False


def parse_events(text):
    events = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfold(text), re.S):
        ev = {"exdates": set(), "rrule": {}}
        for line in block.strip().splitlines():
            if ":" not in line:
                continue
            head, value = line.split(":", 1)
            name, _, params = head.partition(";")
            name = name.upper()
            if name == "DTSTART":
                ev["start"], ev["all_day"] = parse_time(value, params)
            elif name == "DTEND":
                ev["end"], _ = parse_time(value, params)
            elif name == "EXDATE":
                ev["exdates"].update(parse_time(v, params)[0] for v in value.split(",") if v)
            elif name == "RECURRENCE-ID":
                ev["recurrence_id"] = parse_time(value, params)[0]
            elif name == "RRULE":
                ev["rrule"] = dict(p.split("=", 1) for p in value.split(";") if "=" in p)
            elif name in ("UID", "SUMMARY", "LOCATION", "DESCRIPTION"):
                ev[name.lower()] = unescape(value).strip()
        if "start" in ev and "uid" in ev:
            events.append(ev)
    return events


def occurrences(ev, lo, hi):
    """Start datetimes of one event inside [lo, hi). Supports DAILY/WEEKLY/MONTHLY/YEARLY + INTERVAL/UNTIL/COUNT."""
    start, rule = ev["start"], ev["rrule"]
    freq = rule.get("FREQ")
    if not rule or freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") or "BYDAY" in rule or "BYMONTHDAY" in rule:
        # shortcut: BYDAY/BYMONTHDAY rules are not expanded, only the first occurrence is used; upgrade when such rules appear.
        if lo <= start < hi:
            yield start
        return
    interval = int(rule.get("INTERVAL", "1"))
    until = parse_time(rule["UNTIL"], "")[0] if "UNTIL" in rule else None
    count = int(rule["COUNT"]) if "COUNT" in rule else None
    for n in range(MAX_STEPS):
        if count is not None and n >= count:
            return
        if freq == "DAILY":
            cur = start + dt.timedelta(days=n * interval)
        elif freq == "WEEKLY":
            cur = start + dt.timedelta(weeks=n * interval)
        else:
            months = n * interval * (12 if freq == "YEARLY" else 1)
            y, m = start.year + (start.month - 1 + months) // 12, (start.month - 1 + months) % 12 + 1
            try:
                cur = start.replace(year=y, month=m)
            except ValueError:
                continue  # e.g. the 31st in a short month
        if (until and cur > until) or cur >= hi:
            return
        if cur >= lo:
            yield cur


def is_public(title):
    t = title.lower().strip()
    if any(w in t for w in BLOCKED_WORDS):
        return False
    return t.startswith(PUBLIC_PREFIXES) or bool(ADVENT.match(t))


def split_title(summary):
    first = summary.split("\n")[0].strip()
    m = re.match(r"^(.*?)\s*[/|]\s*проповедует\s+(.+)$", first, re.I)
    return (m.group(1).strip(), "Проповедует " + m.group(2).strip()) if m else (first, "")


def build(text, today, days=WINDOW_DAYS):
    lo = dt.datetime.combine(today, dt.time())
    hi = lo + dt.timedelta(days=days)
    events = parse_events(text)
    moved = {(e["uid"], e["recurrence_id"]) for e in events if "recurrence_id" in e}
    out = []
    for ev in events:
        title, note = split_title(ev.get("summary", ""))
        if not title or not is_public(title):
            continue
        duration = ev["end"] - ev["start"] if ev.get("end") else None
        for s in occurrences(ev, lo, hi):
            if s in ev["exdates"] or ("recurrence_id" not in ev and (ev["uid"], s) in moved):
                continue
            end = s + duration if duration and not ev["all_day"] else None
            out.append({
                "id": re.sub(r"[^A-Za-z0-9]", "", ev["uid"])[:12] + s.strftime("%Y%m%d%H%M"),
                "title": title, "note": note,
                "date": s.strftime("%Y-%m-%d"),
                "time": "" if ev["all_day"] else s.strftime("%H:%M"),
                "end": end.strftime("%H:%M") if end and end.date() == s.date() else "",
                "place": ev.get("location", "")[:120],
                "description": ev.get("description", "")[:500],
            })
    out.sort(key=lambda e: (e["date"], e["time"], e["title"]))
    return out


def load(source):
    if source.startswith("webcal://"):
        source = "https://" + source[len("webcal://"):]
    if source.startswith("https://"):
        req = urllib.request.Request(source, headers={"User-Agent": "wol-himki-sync"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    with open(source, encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        events = build(load(sys.argv[1]), dt.datetime.now(TZ).date())
    except (OSError, ValueError) as e:
        sys.exit(f"sync_calendar: failed, keeping the old file: {e}")  # never overwrite good data with nothing
    path = sys.argv[2] if len(sys.argv) > 2 else __file__.rsplit("/tools/", 1)[0] + "/site/data/calendar.json"
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"events": events}, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)
    print(f"{len(events)} public events written to {path}")
