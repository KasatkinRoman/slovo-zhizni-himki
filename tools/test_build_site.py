import datetime as dt
import unittest

import build_site as bs


def ev(**kw):
    base = {"id": "x", "title": "Семинар", "note": "", "date": "2026-12-19", "time": "13:00", "end": "16:00", "place": "", "description": ""}
    return {**base, **kw}


class BuildSiteTest(unittest.TestCase):
    def test_routine_and_label_events_get_no_page(self):
        out = bs.assign_slugs([ev(title="Воскресное богослужение"), ev(title="3 Адвент", time=""), ev(title="Семинар выходного дня")])
        self.assertEqual([e["slug"] for e in out], ["", "", "2026-12-19-seminar-vyhodnogo-dnya"])

    def test_duplicate_titles_same_day_get_distinct_slugs(self):
        out = bs.assign_slugs([ev(), ev(time="18:00")])
        self.assertEqual(len({e["slug"] for e in out}), 2)

    def test_calendar_data_is_escaped(self):
        bad = bs.assign_slugs([ev(title='<script>alert(1)</script>', description='"><img src=x>', place="a&b")])[0]
        page = bs.event_page(bad) + bs.calendar_row(bad) + bs.event_jsonld(bad)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertIn("&lt;script&gt;", page)

    def test_when_formats_russian_date(self):
        self.assertEqual(bs.when(ev()), "Суббота, 19 декабря, 13:00–16:00")

    def test_content_pages_have_title_description_and_clean_body(self):
        pages = list(bs.content_pages())
        self.assertGreaterEqual(len(pages), 6)
        for slug, title, desc, body in pages:
            self.assertTrue(title and desc, slug)
            self.assertNotIn("<!--title", body)
            self.assertIn("<h1", body, slug)  # every page has exactly one visible heading

    def test_with_form_inlines_fixed_kind_form(self):
        html = bs.with_form("<!--form: serve | Хочу служить | Текст-->")
        self.assertIn('name="kind" value="serve"', html)
        self.assertIn('id="request-form"', html)
        self.assertNotIn("<!--form", html)


if __name__ == "__main__":
    unittest.main()
