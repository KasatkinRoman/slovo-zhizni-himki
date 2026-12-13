"""Form endpoint for the site: validates a submission and turns it into a Telegram text."""
import time

MAX_BODY = 4096
RATE_LIMIT, RATE_WINDOW = 5, 3600  # submissions per IP per hour
KINDS = {"first-visit": "Хочу прийти впервые", "home-group": "Хочу в домашнюю группу",
         "prayer": "Молитвенная нужда", "event": "Регистрация на событие", "serve": "Хочу служить"}
_hits = {}


class Rejected(Exception):
    """Reason is shown to the visitor; keep it generic."""


def rate_ok(ip, now=None):
    now = now or time.time()
    recent = [t for t in _hits.get(ip, []) if now - t < RATE_WINDOW]
    if len(recent) >= RATE_LIMIT:
        _hits[ip] = recent
        return False
    _hits[ip] = [*recent, now]
    return True


def build_message(data):
    """Returns None for spam (honeypot filled), the message text otherwise."""
    if not isinstance(data, dict):
        raise Rejected("Некорректная заявка")
    if str(data.get("website", "")).strip():  # honeypot: humans leave it empty
        return None
    if data.get("consent") is not True:
        raise Rejected("Нужно согласие на обработку данных")
    name = " ".join(str(data.get("name", "")).split())[:80]
    contact = " ".join(str(data.get("contact", "")).split())[:80]
    note = " ".join(str(data.get("message", "")).split())[:500]
    kind = KINDS.get(data.get("kind"))
    if not name or not contact or not kind:
        raise Rejected("Заполните имя и контакт")
    lines = [f"Новая заявка с сайта: {kind}", f"Имя: {name}", f"Контакт: {contact}"]
    if note:
        lines.append(f"Сообщение: {note}")
    return "\n".join(lines)
