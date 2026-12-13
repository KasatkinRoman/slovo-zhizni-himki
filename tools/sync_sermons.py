"""Pulls the latest sermons from the church YouTube RSS feed into site/data/sermons.json.
Run from cron (e.g. hourly). Stdlib only; fails loudly and keeps the old file on any error."""
import json
import os
import urllib.request
import xml.etree.ElementTree as ET

CHANNEL_ID = "UCYlim5jA1_KCoBf9wwfEM6g"  # youtube.com/@wolkhimki
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "data", "sermons.json")
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
LIMIT = 12


def parse(xml_bytes):
    sermons = []
    for e in ET.fromstring(xml_bytes).findall("a:entry", NS)[:LIMIT]:
        title = e.findtext("a:title", namespaces=NS)
        preacher = title.split(" / ")[0] if " / " in title else ""
        sermons.append({"id": e.findtext("yt:videoId", namespaces=NS),
                        "date": e.findtext("a:published", namespaces=NS)[:10],
                        "title": title, "preacher": preacher})
    return sermons


if __name__ == "__main__":
    with urllib.request.urlopen(FEED, timeout=30) as r:
        sermons = parse(r.read())
    if not sermons:
        raise SystemExit("feed is empty, keeping the old sermons.json")
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(sermons, f, ensure_ascii=False, indent=2)
    os.replace(tmp, OUT)
    print(f"saved {len(sermons)} sermons")
