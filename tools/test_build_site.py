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
        page = bs.event_page(bad) + bs.calendar_row(bad, "c-yellow") + bs.event_jsonld(bad)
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

    def test_with_form_is_empty_while_forms_are_hidden(self):
        self.assertFalse(bs.SHOW_FORMS)
        self.assertEqual(bs.with_form("a<!--form: serve | Хочу служить | Текст-->b"), "ab")

    def test_donate_page_is_not_built_while_hidden(self):
        self.assertFalse(bs.SHOW_DONATE)
        self.assertNotIn("donate", [slug for slug, *_ in bs.content_pages()])

    def test_with_form_inlines_fixed_kind_form(self):
        bs.SHOW_FORMS = True
        self.addCleanup(setattr, bs, "SHOW_FORMS", False)
        html = bs.with_form("<!--form: serve | Хочу служить | Текст-->")
        self.assertIn('name="kind" value="serve"', html)
        self.assertIn('id="request-form"', html)
        self.assertIn("Написать нам", html)
        self.assertNotIn("<!--form", html)
        self.assertNotIn('name="message"', html)  # only prayer requests get a free-text field

    def test_with_form_prayer_has_message_field(self):
        bs.SHOW_FORMS = True
        self.addCleanup(setattr, bs, "SHOW_FORMS", False)
        self.assertIn('name="message"', bs.with_form("<!--form: prayer | Написать нам | Текст-->"))

    def test_events_block_renders_linked_cards_for_next_events_only(self):
        events = bs.assign_slugs([ev(title="Воскресное богослужение")] + [ev(title=f"Событие {i}", date=f"2026-12-2{i}") for i in range(6)])
        html = bs.events_block(events)
        self.assertEqual(html.count('<article class="ev '), bs.HOME_EVENTS)
        self.assertNotIn("Воскресное богослужение", html)  # routine services have no page and no card
        self.assertIn('href="/events/2026-12-20-sobytie-0/"', html)
        self.assertIn("20 декабря", html)
        self.assertIn("воскресенье, 13:00", html)
        self.assertNotIn("c-white", html)
        self.assertNotIn("ev-empty", html)

    def test_events_block_escapes_titles(self):
        html = bs.events_block(bs.assign_slugs([ev(title="<b>x</b>")]))
        self.assertNotIn("<b>x", html)
        self.assertIn("&lt;b&gt;x", html)

    def test_events_block_empty_state(self):
        for events in ([], bs.assign_slugs([ev(title="Воскресное богослужение")])):
            html = bs.events_block(events)
            self.assertIn('class="ev-empty"', html)
            self.assertIn("Воскресное служение в 11:00 проходит каждую неделю", html)
            self.assertNotIn("<article", html)

    def test_shell_marks_current_section_and_focusable_main(self):
        header = '<header class="top"><a href="/about/">О нас</a><a href="/calendar/">События</a></header>'
        about = bs.shell("t", "d", "<h1>x</h1>", header, "", "/about/")
        self.assertIn('<a href="/about/" aria-current="page">', about)
        self.assertEqual(about.count("aria-current"), 1)
        self.assertIn('<main id="main" tabindex="-1">', about)
        event = bs.shell("t", "d", "", header, "", "/events/2026-12-19-x/")  # event pages belong to the calendar
        self.assertIn('<a href="/calendar/" aria-current="page">', event)

    def test_events_block_tags_only_the_featured_card(self):
        html = bs.events_block(bs.assign_slugs([ev(title=f"Событие {i}", date=f"2026-12-2{i}") for i in range(3)]))
        self.assertEqual(html.count('class="ev-tag"'), 1)
        self.assertLess(html.index("ev-tag"), html.index("Событие 1"))

    def test_calendar_all_day_label_is_a_tag_without_date_block(self):
        label = bs.calendar_row(bs.assign_slugs([ev(title="3 Адвент", time="", end="")])[0], "c-teal")
        self.assertIn('class="tag"', label)
        self.assertIn("19 декабря · 3 Адвент", label)
        self.assertNotIn("cal-date", label)
        timed = bs.calendar_row(bs.assign_slugs([ev()])[0], "c-teal")
        self.assertIn('class="cal-date c-teal"', timed)

    def test_event_page_has_colour_date_panel(self):
        html = bs.event_page(bs.assign_slugs([ev()])[0], "c-orange")
        self.assertIn('class="date-panel c-orange" aria-hidden="true"', html)
        self.assertIn("<span>19</span><span>дек</span>", html)
        self.assertIn('class="wrap split"', html)

    def test_shell_has_link_preview_tags_and_url_tags_only_with_site_url(self):
        old = bs.SITE_URL
        try:
            bs.SITE_URL = ""
            page = bs.shell('Тест "x"', "Описание", "", "<header></header>", "", "/about/")
            self.assertIn('<meta property="og:title" content="Тест &quot;x&quot;">', page)
            self.assertIn('<meta property="og:description" content="Описание">', page)
            self.assertNotIn("canonical", page)
            self.assertNotIn("og:image", page)
            bs.SITE_URL = "https://example.ru"
            page = bs.shell("t", "d", "", "<header></header>", "", "/about/")
            self.assertIn('<link rel="canonical" href="https://example.ru/about/">', page)
            self.assertIn('<meta property="og:url" content="https://example.ru/about/">', page)
            self.assertIn('<meta property="og:image" content="https://example.ru/assets/hero-live.jpg">', page)
        finally:
            bs.SITE_URL = old

    def test_inline_form_has_required_note(self):
        bs.SHOW_FORMS = True
        self.addCleanup(setattr, bs, "SHOW_FORMS", False)
        self.assertIn("* — обязательное поле", bs.with_form("<!--form: serve | Хочу служить | Текст-->"))


if __name__ == "__main__":
    unittest.main()
