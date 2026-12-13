"""Data layer: the only code that writes the site's JSON files. Stdlib only."""
import datetime as dt
import json
import os
import re
import tempfile
import threading

DATA_DIR = os.environ.get(
    "SITE_DATA_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "data"),
)
LOG_PATH = os.environ.get(
    "CHANGE_LOG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "changes.jsonl")
)
MAX_BANNER = 160
_lock = threading.Lock()


class ValidationError(ValueError):
    """Message is safe to show to the admin."""


def _path(name):
    return os.path.join(DATA_DIR, name)


def _read(name, default):
    try:
        with open(_path(name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def _write_atomic(name, obj):
    fd, tmp = tempfile.mkstemp(dir=DATA_DIR, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _path(name))  # atomic: the site never sees half a file


def _log(actor, action, detail):
    entry = {"at": dt.datetime.now().isoformat(timespec="seconds"), "actor": actor,
             "action": action, "detail": detail}
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _clean(text, limit, field, required=False):
    text = " ".join(text.split())
    if required and not text:
        raise ValidationError(f"Поле «{field}» не может быть пустым")
    if len(text) > limit:
        raise ValidationError(f"Поле «{field}» длиннее {limit} символов")
    return text


def set_banner(actor, text):
    """Empty text switches the banner off."""
    text = _clean(text or "", MAX_BANNER, "объявление")
    with _lock:
        site = _read("site.json", {})
        _write_atomic("site.json", {**site, "banner": {"text": text, "active": bool(text)}})
        _log(actor, "set_banner", text)
    return text


# ---- Live broadcast -------------------------------------------------------
LIVE_TTL_HOURS = 4  # a forgotten manual link must not keep the player up all week
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
VK_HOSTS = {"vk.com", "www.vk.com", "m.vk.com", "vk.ru", "www.vk.ru", "m.vk.ru", "vkvideo.ru", "www.vkvideo.ru"}
_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_VK_VIDEO = re.compile(r"video(-?\d+)_(\d+)")


def parse_live_url(url):
    """Returns ("youtube", id) or ("vk", (oid, id)). Anything else is rejected."""
    from urllib.parse import parse_qs, urlparse
    u = urlparse(url.strip())
    host = (u.hostname or "").lower()
    if u.scheme not in ("http", "https"):
        raise ValidationError("Нужна ссылка на видео YouTube или ВКонтакте")
    if host in YT_HOSTS:
        vid = u.path.strip("/").split("/")[-1] if host == "youtu.be" else None
        if host != "youtu.be":
            vid = (parse_qs(u.query).get("v") or [u.path.strip("/").split("/")[-1]])[0]
        if vid and _YT_ID.fullmatch(vid):
            return "youtube", vid
    if host in VK_HOSTS:
        q = parse_qs(u.query)
        if u.path.endswith("video_ext.php") and q.get("oid") and q.get("id"):
            h = (q.get("hash") or [""])[0]
            if re.fullmatch(r"-?\d+", q["oid"][0]) and re.fullmatch(r"\d+", q["id"][0]) and re.fullmatch(r"[0-9a-f]{0,32}", h):
                return "vk", (q["oid"][0], q["id"][0], h)
        m = _VK_VIDEO.search(u.path + "?" + u.query)
        if m:
            return "vk", (m[1], m[2], "")
    raise ValidationError("Не нашёл номер видео в ссылке. Нужна ссылка вида vkvideo.ru/video-80421017_456239742, адрес плеера из «Поделиться → Экспортировать» или youtube.com/watch?v=...")


def _live_state():
    return _read("live.json", {"on": False, "until": "", "title": "Воскресное служение",
                               "youtube": {"id": ""}, "vk": {"oid": "", "id": "", "hash": ""}})


def _until(now, minutes=LIVE_TTL_HOURS * 60):
    return (now + dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def set_live(actor, url, now=None):
    """Manual: turn the player on for one platform. Expires after LIVE_TTL_HOURS."""
    now = now or dt.datetime.now(dt.timezone.utc)
    kind, ref = parse_live_url(url)
    with _lock:
        live = _live_state()
        slot = {"youtube": {"id": ref}} if kind == "youtube" else {"vk": {"oid": ref[0], "id": ref[1], "hash": ref[2]}}
        live = {**live, **slot, "on": True, "until": _until(now)}
        _write_atomic("live.json", live)
        _log(actor, "set_live", {"kind": kind, "ref": ref})
    return kind


def set_live_off(actor):
    with _lock:
        live = {**_live_state(), "on": False, "until": "", "youtube": {"id": ""}, "vk": {"oid": "", "id": "", "hash": ""}}
        _write_atomic("live.json", live)
        _log(actor, "set_live_off", "")


def set_youtube_auto(video_id, now=None):
    """Called by tools/check_live.py. video_id=None means 'not live'; manual VK stays untouched."""
    now = now or dt.datetime.now(dt.timezone.utc)
    with _lock:
        live = _live_state()
        if video_id:
            new = {**live, "youtube": {"id": video_id}, "on": True, "until": _until(now, 15)}
        elif live["youtube"]["id"]:
            vk_on = bool(live["vk"]["id"]) and live.get("until", "") > _until(now, 0)
            new = {**live, "youtube": {"id": ""}, "on": vk_on, "until": live["until"] if vk_on else ""}
        else:
            return live
        _write_atomic("live.json", new)
    return new


def live_status():
    live = _live_state()
    parts = []
    if live["youtube"]["id"]:
        parts.append("YouTube " + live["youtube"]["id"])
    if live["vk"]["id"]:
        parts.append(f"VK video{live['vk']['oid']}_{live['vk']['id']}")
    return ("Эфир включён: " + ", ".join(parts) + f" (до {live['until']} UTC)") if live["on"] and parts else "Эфир выключен."
