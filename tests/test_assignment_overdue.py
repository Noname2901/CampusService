"""CS-16: «Тағайындау кешікті» — 24 жұмыс сағаты, бекітілген жұмыс күнтізбесі бойынша.

Кесте: дс–жм 09:00–18:00, түскі үзіліс 13:00–14:00, Asia/Almaty. Ерекшеліктер — WorkCalendarDay.
"""
from datetime import date, datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from campus.models import CalendarDayKind, IssueCategory, Room, WorkCalendarDay
from campus.workcalendar import add_working_time, working_time_between
from tickets import services
from tickets.models import Status, Ticket
from tickets.overdue import ASSIGNMENT_LIMIT, assignment_deadline

from .helpers import make_user

TZ = ZoneInfo("Asia/Almaty")
BADGE = "Assignment overdue"


def at(y, m, d, hh=9, mm=0, ss=0):
    return datetime(y, m, d, hh, mm, ss, tzinfo=TZ)


class WorkCalendarTests(TestCase):
    """Есептеу: түн, түскі үзіліс, демалыс, мереке, ауыстырулар."""

    def deadline(self, start):
        return add_working_time(start, ASSIGNMENT_LIMIT)

    def test_project_time_zone_is_astana_time(self):
        self.assertEqual(settings.TIME_ZONE, "Asia/Almaty")
        self.assertEqual(at(2026, 12, 7).utcoffset(), timedelta(hours=5))

    def test_three_full_working_days(self):
        # Дс 09:00 → Ср 18:00 (8 сағат × 3 күн).
        self.assertEqual(self.deadline(at(2026, 12, 7, 9)), at(2026, 12, 9, 18))

    def test_lunch_break_is_not_counted(self):
        self.assertEqual(add_working_time(at(2026, 12, 7, 12), timedelta(hours=2)), at(2026, 12, 7, 15))
        self.assertEqual(working_time_between(at(2026, 12, 7, 12, 30), at(2026, 12, 7, 14, 30)), timedelta(hours=1))

    def test_friday_evening_to_wednesday(self):
        # Жм 17:00 → 1 сағ (жм) + 8 (дс) + 8 (сс) + 7 (ср) → Ср 17:00; сенбі мен жексенбі есепке кірмейді.
        self.assertEqual(self.deadline(at(2026, 12, 4, 17)), at(2026, 12, 9, 17))

    def test_night_and_weekend_submission_starts_on_monday_morning(self):
        for created in (at(2026, 12, 5, 22), at(2026, 12, 6, 3), at(2026, 12, 7, 7, 30)):
            with self.subTest(created=created):
                self.assertEqual(self.deadline(created), at(2026, 12, 9, 18))

    def test_submission_after_hours_starts_next_morning(self):
        self.assertEqual(self.deadline(at(2026, 12, 7, 19)), at(2026, 12, 10, 18))

    def test_holiday_is_skipped(self):
        # 16 желтоқсан (ср) — Тәуелсіздік күні.
        self.assertEqual(self.deadline(at(2026, 12, 14, 9)), at(2026, 12, 17, 18))

    def test_nauryz_and_transferred_days_off_2026(self):
        # 23 наурыз — мереке, 24 және 25 наурыз — ауыстырылған демалыс (ресми күнтізбе 2026).
        self.assertEqual(self.deadline(at(2026, 3, 20, 9)), at(2026, 3, 27, 18))

    def test_working_saturday_counts(self):
        WorkCalendarDay.objects.create(date=date(2026, 12, 12), kind=CalendarDayKind.WORKDAY, name="Жұмыс сенбісі")
        self.assertEqual(self.deadline(at(2026, 12, 11, 9)), at(2026, 12, 14, 18))

    def test_manual_day_off_counts(self):
        WorkCalendarDay.objects.create(date=date(2026, 12, 8), name="Қолмен енгізілген демалыс")
        self.assertEqual(self.deadline(at(2026, 12, 7, 9)), at(2026, 12, 10, 18))

    def test_between_matches_deadline(self):
        for start in (at(2026, 12, 4, 17), at(2026, 3, 20, 11, 15), at(2026, 12, 14, 13, 30)):
            with self.subTest(start=start):
                self.assertEqual(working_time_between(start, self.deadline(start)), ASSIGNMENT_LIMIT)


class SeededCalendarTests(TestCase):
    """Миграциядағы күндер: 2026 — ресми күнтізбе, 2027 — тек заңдағы күндер."""

    def days(self, year):
        return set(WorkCalendarDay.objects.filter(date__year=year).values_list("date", flat=True))

    def test_2026_holidays_and_transfers(self):
        days = self.days(2026)
        self.assertEqual(len(days), 20)
        for day in (date(2026, 3, 9), date(2026, 3, 24), date(2026, 3, 25), date(2026, 5, 11), date(2026, 10, 26),
                    date(2026, 5, 27), date(2026, 1, 7), date(2026, 3, 15)):
            self.assertIn(day, days)
        self.assertNotIn(date(2026, 8, 30), days)  # Конституция күні енді 15 наурыз

    def test_2027_holidays_transfers_and_kurban_ait(self):
        days = dict(WorkCalendarDay.objects.filter(date__year=2027).values_list("date", "source"))
        self.assertEqual(len(days), 19)
        self.assertIn(date(2027, 3, 15), days)
        # Заң, 5-бап: демалысқа сәйкес келген мереке келесі жұмыс күніне ауысады.
        for day in (date(2027, 1, 4), date(2027, 3, 24), date(2027, 5, 3), date(2027, 5, 10)):
            with self.subTest(day=day):
                self.assertIn("ст. 5", days[day])
        self.assertIn("ст. 84", days[date(2027, 1, 7)])
        # Құрбан айт 16 мамыр (жексенбі), ҚМДБ күнтізбесі, ауыстырылмайды: 17 мамыр — жұмыс күні.
        self.assertIn("ДУМК", days[date(2027, 5, 16)])
        self.assertNotIn(date(2027, 5, 17), days)
        self.assertFalse(WorkCalendarDay.objects.exclude(kind=CalendarDayKind.DAY_OFF).exists())

    def test_2027_calendar_in_working_hours(self):
        deadline = lambda start: add_working_time(start, ASSIGNMENT_LIMIT)
        # 7 қаңтар (бс) — Рождество: ср 8 + жм 8 + дс 8.
        self.assertEqual(deadline(at(2027, 1, 6, 9)), at(2027, 1, 11, 18))
        # 1 қаңтар (жм) мереке, 4 қаңтар (дс) — ауыстырылған демалыс.
        self.assertEqual(deadline(at(2026, 12, 31, 9)), at(2027, 1, 6, 18))
        # 3 мамыр (дс) — ауыстырылған демалыс, 7 мамыр (жм) — мереке.
        self.assertEqual(deadline(at(2027, 4, 30, 9)), at(2027, 5, 5, 18))
        # 10 мамыр (дс) — ауыстырылған демалыс.
        self.assertEqual(deadline(at(2027, 5, 6, 9)), at(2027, 5, 12, 18))
        # Құрбан айт жексенбіге түседі, ауыстыру жоқ: 17 мамыр (дс) жұмыс күні.
        self.assertEqual(deadline(at(2027, 5, 14, 9)), at(2027, 5, 18, 18))

    def test_admin_group_can_edit_calendar(self):
        admin = make_user(Role.ADMIN, email="cal-admin@nur.example")
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("admin:campus_workcalendarday_changelist")).status_code, 200)
        response = self.client.post(reverse("admin:campus_workcalendarday_add"), {
            "date": "2028-01-03", "kind": "day_off", "name": "Демалыс күні (қолмен енгізілген)", "source": "Үкімет қаулысы",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(WorkCalendarDay.objects.filter(date=date(2028, 1, 3)).exists())
        student = make_user(Role.STUDENT, email="cal-student@nur.example")
        self.client.force_login(student)
        self.assertNotEqual(self.client.get(reverse("admin:campus_workcalendarday_changelist")).status_code, 200)


class QueueBadgeTests(TestCase):
    CREATED = at(2026, 12, 7, 9)       # дүйсенбі
    BOUNDARY = at(2026, 12, 9, 18)     # дәл 24 жұмыс сағаты

    def setUp(self):
        self.admin = make_user(Role.ADMIN)
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example")
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        room = Room.objects.get(building__code="C", number="101")
        category = IssueCategory.objects.get(code="computer")
        self.ticket = services.create_ticket(self.student, room, category, "PC-07 қосылмайды")
        Ticket.objects.filter(pk=self.ticket.pk).update(created_at=self.CREATED)
        self.ticket.refresh_from_db()

    def queue(self, now, user=None, lang="en", url=None):
        self.client.force_login(user or self.admin)
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
        with mock.patch("tickets.overdue.timezone.now", return_value=now):
            return self.client.get(url or reverse("queue"))

    def test_boundary_exactly_24_working_hours(self):
        self.assertEqual(assignment_deadline(self.ticket), self.BOUNDARY)
        self.assertNotContains(self.queue(self.BOUNDARY - timedelta(seconds=1)), BADGE)
        self.assertContains(self.queue(self.BOUNDARY), BADGE)
        self.assertContains(self.queue(self.BOUNDARY + timedelta(days=1)), BADGE)

    def test_nights_and_weekend_do_not_count(self):
        # Жм 17:00 тіркелген өтінім: дс кешке әлі 17 жұмыс сағаты ғана.
        Ticket.objects.filter(pk=self.ticket.pk).update(created_at=at(2026, 12, 4, 17))
        self.assertNotContains(self.queue(at(2026, 12, 8, 23, 59)), BADGE)
        self.assertNotContains(self.queue(at(2026, 12, 9, 16, 59)), BADGE)
        self.assertContains(self.queue(at(2026, 12, 9, 17)), BADGE)

    def test_holiday_does_not_count(self):
        Ticket.objects.filter(pk=self.ticket.pk).update(created_at=at(2026, 12, 14, 9))
        # 16 желтоқсан — мереке: ср кешке әлі 16 сағат.
        self.assertNotContains(self.queue(at(2026, 12, 16, 18)), BADGE)
        self.assertNotContains(self.queue(at(2026, 12, 17, 17, 59)), BADGE)
        self.assertContains(self.queue(at(2026, 12, 17, 18)), BADGE)

    def test_badge_disappears_after_assignment_and_returns_if_removed(self):
        late = self.BOUNDARY + timedelta(hours=1)
        self.assertContains(self.queue(late), BADGE)
        services.assign(self.ticket, self.it, self.admin)
        self.assertNotContains(self.queue(late), BADGE)
        self.assertNotContains(self.queue(late, url=reverse("queue") + "?view=all"), BADGE)
        # Маман алынып тасталса — есеп қайтадан created_at-тан, сондықтан белгі бірден қайтады.
        Ticket.objects.filter(pk=self.ticket.pk).update(assignee=None, status=Status.NEW)
        self.assertContains(self.queue(late), BADGE)
        self.assertNotContains(self.queue(self.BOUNDARY - timedelta(minutes=1)), BADGE)

    def test_finished_requests_have_no_badge(self):
        for status in (Status.SOLVED, Status.CLOSED):
            with self.subTest(status=status):
                Ticket.objects.filter(pk=self.ticket.pk).update(status=status, assignee=None)
                self.assertNotContains(self.queue(self.BOUNDARY, url=reverse("queue") + "?view=all"), BADGE)

    def test_only_admin_sees_badge(self):
        self.assertNotContains(self.queue(self.BOUNDARY, user=self.it), BADGE)

    def test_admin_dashboard_shows_badge(self):
        page = self.queue(self.BOUNDARY, url=reverse("dashboard"))
        self.assertContains(page, BADGE)

    def test_badge_in_three_languages(self):
        for lang, text in (("kk", "Тағайындау кешікті"), ("ru", "Назначение просрочено"), ("en", "Assignment overdue")):
            with self.subTest(lang=lang):
                self.assertContains(self.queue(self.BOUNDARY, lang=lang), text)
