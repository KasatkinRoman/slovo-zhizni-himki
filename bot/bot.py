"""Telegram admin bot + form endpoint for the church site. Stdlib only.

Env: BOT_TOKEN, ADMIN_IDS (comma-separated Telegram user ids), HTTP_PORT (default 8081),
     TRUST_PROXY=1 to read the client IP from X-Real-IP (only behind nginx).
Only ADMIN_IDS can use the bot; everyone else is ignored silently.
"""
import json
import os
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests_api
import store

TOKEN = os.environ.get("BOT_TOKEN", "")
ADMINS = {int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip()}
API = f"https://api.telegram.org/bot{TOKEN}/"

HELP = (
    "Команды:\n"
    "/banner Текст — плашка-объявление на сайте\n"
    "/banner — убрать плашку\n"
    "/live ссылка — включить эфир (YouTube или ВК), плеер появится на главной\n"
    "/live off — выключить эфир, /live — статус\n"
    "/cancel — отменить\n\n"
    "События добавляются в календаре «Слово жизни Химки» (Apple Календарь), сайт обновится сам в течение 10 минут."
)
_state = {}  # chat_id -> {"confirm": (action, payload)}


def call(method, **params):
    req = urllib.request.Request(API + method, json.dumps(params).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def say(chat, text, buttons=None):
    params = {"chat_id": chat, "text": text}
    if buttons:
        params["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in buttons]]}
    call("sendMessage", **params)


def ask_confirm(chat, text, action, payload):
    _state[chat] = {"confirm": (action, payload)}
    say(chat, text + "\n\nПрименить на сайте?", [("Да", "yes"), ("Отмена", "no")])


def handle_text(chat, user, text):
    text = text.strip()
    st = _state.get(chat)
    if text.startswith("/cancel"):
        _state.pop(chat, None)
        return say(chat, "Отменено.")
    if text.startswith("/start") or text.startswith("/help"):
        return say(chat, HELP)
    if text.startswith("/banner"):
        body = text[7:].strip()
        label = f"Плашка: «{body}»" if body else "Убрать плашку с сайта"
        return ask_confirm(chat, label, "banner", body)
    if text.startswith("/live"):
        arg = text[5:].strip()
        if not arg:
            return say(chat, store.live_status())
        if arg.lower() in ("off", "выкл", "стоп"):
            return ask_confirm(chat, "Выключить эфир на сайте", "live_off", None)
        try:
            kind, _ = store.parse_live_url(arg)
        except store.ValidationError as e:
            return say(chat, str(e))
        return ask_confirm(chat, f"Включить эфир ({'YouTube' if kind == 'youtube' else 'ВКонтакте'}) на главной странице", "live_on", arg)
    say(chat, HELP)


def handle_callback(chat, user, answer):
    st = _state.pop(chat, None)
    if not st or "confirm" not in st or answer != "yes":
        return say(chat, "Отменено.")
    action, payload = st["confirm"]
    try:
        if action == "live_on":
            store.set_live(user, payload)
            say(chat, "Эфир включён. " + store.live_status())
        elif action == "live_off":
            store.set_live_off(user)
            say(chat, "Эфир выключен.")
        elif action == "banner":
            say(chat, "Плашка обновлена." if store.set_banner(user, payload) else "Плашка убрана.")
    except store.ValidationError as e:
        say(chat, f"Не вышло: {e}")


def handle_update(u):
    if "callback_query" in u:
        cq = u["callback_query"]
        if cq["from"]["id"] in ADMINS:
            call("answerCallbackQuery", callback_query_id=cq["id"])
            handle_callback(cq["message"]["chat"]["id"], cq["from"]["id"], cq["data"])
        return
    msg = u.get("message")
    if msg and msg.get("text") and msg["from"]["id"] in ADMINS and msg["chat"]["type"] == "private":
        handle_text(msg["chat"]["id"], msg["from"]["id"], msg["text"])


class FormHandler(BaseHTTPRequestHandler):
    def _reply(self, code, body):
        raw = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if self.path != "/api/request":
            return self._reply(404, {"error": "not found"})
        ip = self.headers.get("X-Real-IP") if os.environ.get("TRUST_PROXY") else self.client_address[0]
        size = int(self.headers.get("Content-Length") or 0)
        if size > requests_api.MAX_BODY:
            return self._reply(413, {"error": "Слишком большая заявка"})
        if not requests_api.rate_ok(ip or "?"):
            return self._reply(429, {"error": "Слишком много заявок, попробуйте позже"})
        try:
            msg = requests_api.build_message(json.loads(self.rfile.read(size) or b"{}"))
        except (requests_api.Rejected, json.JSONDecodeError) as e:
            return self._reply(400, {"error": str(e) if isinstance(e, requests_api.Rejected) else "Некорректная заявка"})
        for admin in (ADMINS if msg else ()):
            try:
                say(admin, msg)
            except Exception as e:  # one unreachable admin must not lose the request
                print("notify failed:", type(e).__name__, file=sys.stderr)
        self._reply(200, {"ok": True})

    def log_message(self, *args):  # no access log: it would contain visitors' IPs
        pass


def main():
    if not TOKEN or not ADMINS:
        sys.exit("Set BOT_TOKEN and ADMIN_IDS")
    port = int(os.environ.get("HTTP_PORT", "8081"))
    server = ThreadingHTTPServer(("127.0.0.1", port), FormHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    offset = 0
    while True:
        try:
            for u in call("getUpdates", offset=offset, timeout=30)["result"]:
                offset = u["update_id"] + 1
                handle_update(u)
        except Exception as e:
            print("poll error:", type(e).__name__, file=sys.stderr)
            threading.Event().wait(5)


if __name__ == "__main__":
    main()
