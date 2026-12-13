import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
TMP = tempfile.mkdtemp()
os.environ["SITE_DATA_DIR"] = TMP
os.environ["CHANGE_LOG"] = os.path.join(TMP, "changes.jsonl")
import requests_api  # noqa: E402
import store  # noqa: E402



class StoreTest(unittest.TestCase):
    def setUp(self):
        for f in os.listdir(TMP):
            os.remove(os.path.join(TMP, f))

    def test_banner_on_off_and_change_log(self):
        store.set_banner(7, "Служение онлайн")
        site = json.load(open(os.path.join(TMP, "site.json"), encoding="utf-8"))
        self.assertEqual(site["banner"], {"text": "Служение онлайн", "active": True})
        store.set_banner(7, "")
        site = json.load(open(os.path.join(TMP, "site.json"), encoding="utf-8"))
        self.assertFalse(site["banner"]["active"])
        self.assertEqual(len(open(os.environ["CHANGE_LOG"], encoding="utf-8").read().splitlines()), 2)


class RequestTest(unittest.TestCase):
    good = {"name": "Анна", "contact": "@anna", "kind": "first-visit", "consent": True}

    def test_good_request_builds_message(self):
        self.assertIn("Анна", requests_api.build_message(self.good))

    def test_honeypot_is_dropped_silently(self):
        self.assertIsNone(requests_api.build_message({**self.good, "website": "http://spam"}))

    def test_requires_consent_and_fields(self):
        for bad in ({**self.good, "consent": False}, {**self.good, "name": ""}, {**self.good, "kind": "x"}, []):
            with self.assertRaises(requests_api.Rejected):
                requests_api.build_message(bad)

    def test_serve_kind_is_accepted(self):
        self.assertIn("Хочу служить", requests_api.build_message({**self.good, "kind": "serve"}))

    def test_rate_limit(self):
        ok = [requests_api.rate_ok("1.2.3.4", now=1000.0) for _ in range(6)]
        self.assertEqual(ok, [True] * 5 + [False])


class LiveTest(unittest.TestCase):
    NOW = dt.datetime(2026, 12, 13, 8, 0, tzinfo=dt.timezone.utc)

    def setUp(self):
        for f in os.listdir(TMP):
            os.remove(os.path.join(TMP, f))

    def live(self):
        with open(os.path.join(TMP, "live.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_parses_supported_links_only(self):
        cases = {
            "https://www.youtube.com/watch?v=nJ1LYCJa_k8&t=5": ("youtube", "nJ1LYCJa_k8"),
            "https://youtu.be/nJ1LYCJa_k8": ("youtube", "nJ1LYCJa_k8"),
            "https://www.youtube.com/live/nJ1LYCJa_k8": ("youtube", "nJ1LYCJa_k8"),
            "https://vkvideo.ru/video-80421017_456239742": ("vk", ("-80421017", "456239742", "")),
            "https://vk.com/video_ext.php?oid=-80421017&id=456239742&hash=0123456789abcdef": ("vk", ("-80421017", "456239742", "0123456789abcdef")),
            "https://vk.com/wolkhimki?z=video-80421017_456239742%2Fpl": ("vk", ("-80421017", "456239742", "")),
        }
        for url, want in cases.items():
            self.assertEqual(store.parse_live_url(url), want, url)
        for bad in ["https://evil.example/video-1_2", "javascript:alert(1)", "https://youtube.com/watch?v=short", "https://vk.com/wolkhimki"]:
            with self.assertRaises(store.ValidationError):
                store.parse_live_url(bad)

    def test_manual_on_sets_expiry_and_off_clears(self):
        store.set_live(1, "https://vkvideo.ru/video-80421017_456239742", now=self.NOW)
        live = self.live()
        self.assertTrue(live["on"])
        self.assertEqual(live["until"], "2026-12-13T12:00:00Z")
        self.assertEqual(live["vk"], {"oid": "-80421017", "id": "456239742", "hash": ""})
        store.set_live_off(1)
        self.assertEqual((self.live()["on"], self.live()["vk"]["id"]), (False, ""))

    def test_youtube_auto_on_off_keeps_manual_vk(self):
        store.set_live(1, "https://vkvideo.ru/video-80421017_456239742", now=self.NOW)
        store.set_youtube_auto("nJ1LYCJa_k8", now=self.NOW)
        self.assertEqual(self.live()["youtube"]["id"], "nJ1LYCJa_k8")
        store.set_youtube_auto(None, now=self.NOW)
        live = self.live()
        self.assertEqual(live["youtube"]["id"], "")
        self.assertTrue(live["on"])  # VK was set by hand and is still within its 4 hours
        self.assertEqual(live["vk"]["id"], "456239742")

    def test_youtube_auto_off_when_nothing_else_is_on(self):
        store.set_youtube_auto("nJ1LYCJa_k8", now=self.NOW)
        store.set_youtube_auto(None, now=self.NOW)
        self.assertFalse(self.live()["on"])


class CheckLiveTest(unittest.TestCase):
    def test_find_live_id(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
        import check_live
        live = '<link rel="canonical" href="https://www.youtube.com/watch?v=nJ1LYCJa_k8">..."isLiveNow":true...'
        self.assertEqual(check_live.find_live_id(live), "nJ1LYCJa_k8")
        self.assertIsNone(check_live.find_live_id(live.replace("true", "false")))
        self.assertIsNone(check_live.find_live_id('<link rel="canonical" href="https://www.youtube.com/channel/x">'))


if __name__ == "__main__":
    unittest.main()
