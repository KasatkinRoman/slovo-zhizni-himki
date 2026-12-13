import datetime as dt
import unittest

import sync_calendar as sc

ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:a1
SUMMARY:Воскресное богослужение/проповедует Сергей Сильченков
DTSTART;TZID=Europe/Moscow:20261213T110000
DTEND;TZID=Europe/Moscow:20261213T130000
LOCATION:Химки\\, ул. Кирова 10с1
END:VEVENT
BEGIN:VEVENT
UID:b2
SUMMARY:Сергей Ахремкин день рождения
DTSTART;VALUE=DATE:20240102
RRULE:FREQ=YEARLY
END:VEVENT
BEGIN:VEVENT
UID:c3
SUMMARY:Планерка. Рождество и новый год.
DTSTART;TZID=Europe/Moscow:20261215T180000
END:VEVENT
BEGIN:VEVENT
UID:d4
SUMMARY:Молитвенное служение
DTSTART;TZID=Europe/Moscow:20261203T193000
RRULE:FREQ=WEEKLY;INTERVAL=2;UNTIL=20270101T000000Z
EXDATE;TZID=Europe/Moscow:20261231T193000
END:VEVENT
BEGIN:VEVENT
UID:e5
SUMMARY:3 Адвент
DTSTART;VALUE=DATE:20261213
END:VEVENT
END:VCALENDAR
"""
TODAY = dt.date(2026, 12, 13)


class SyncCalendarTest(unittest.TestCase):
    def setUp(self):
        self.out = sc.build(ICS, TODAY)

    def test_private_events_are_dropped(self):
        titles = " ".join(e["title"] for e in self.out)
        self.assertNotIn("рождения", titles)
        self.assertNotIn("Планерка", titles)

    def test_preacher_moves_to_note_and_place_unescaped(self):
        e = next(e for e in self.out if e["title"] == "Воскресное богослужение")
        self.assertEqual((e["note"], e["time"], e["end"], e["place"]), ("Проповедует Сергей Сильченков", "11:00", "13:00", "Химки, ул. Кирова 10с1"))

    def test_biweekly_rule_respects_until_and_window(self):
        dates = [e["date"] for e in self.out if e["title"] == "Молитвенное служение"]
        self.assertEqual(dates, ["2026-12-17"])  # 12-03 is before today; 12-31 is excluded by EXDATE; the next one is after UNTIL

    def test_exdate_removes_occurrence(self):
        ics = ICS.replace("EXDATE;TZID=Europe/Moscow:20261231T193000", "EXDATE;TZID=Europe/Moscow:20261217T193000")
        dates = [e["date"] for e in sc.build(ics, TODAY) if e["title"] == "Молитвенное служение"]
        self.assertEqual(dates, ["2026-12-31"])

    def test_all_day_and_advent_pattern(self):
        e = next(e for e in self.out if e["title"] == "3 Адвент")
        self.assertEqual((e["date"], e["time"]), ("2026-12-13", ""))


if __name__ == "__main__":
    unittest.main()
