"""Checks whether the church YouTube channel is live and updates site/data/live.json.

Run from cron every minute (e.g. Sundays 10:00-14:00 MSK, otherwise every 10 minutes).
Only touches the YouTube part: a VK link set by hand through the bot is left alone.
"""
import re
import sys
import urllib.request

sys.path.insert(0, __file__.rsplit("/tools/", 1)[0] + "/bot")
import store  # noqa: E402

CHANNEL_ID = "UCYlim5jA1_KCoBf9wwfEM6g"
LIVE_URL = f"https://www.youtube.com/channel/{CHANNEL_ID}/live"
_CANONICAL = re.compile(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([A-Za-z0-9_-]{11})"')


def find_live_id(html):
    # shortcut: relies on YouTube page markup; if it stops matching, switch to the Data API (search.list eventType=live).
    if '"isLiveNow":true' not in html:
        return None
    m = _CANONICAL.search(html)
    return m.group(1) if m else None


def fetch(url=LIVE_URL):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "ru"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", "replace")


if __name__ == "__main__":
    try:
        html = fetch()
    except OSError as e:
        print(f"check_live: fetch failed, leaving live.json as is: {e}", file=sys.stderr)
        sys.exit(1)  # a network error must not switch a running broadcast off
    print(store.set_youtube_auto(find_live_id(html)))
