"""6-кезең: жеке дедлайндар және email еске салғыштар (product-plan.md, 4.3)."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from deadlines.models import Deadline
from mailer.models import MessageKind, MessageStatus, OutboxMessage
from mailer.outbox import process_outbox

from .helpers import make_user

ALMATY = ZoneInfo("Asia/Almaty")


def local(dt):
    return dt.astimezone(ALMATY).strftime("%Y-%m-%dT%H:%M")


class Base(TestCase):
    def setUp(self):
        self.owner = make_user(Role.STUDENT, email="owner@nur.example")
        self.other = make_user(Role.STUDENT, email="other@nur.example")
        self.client.force_login(self.owner)
        self.due = (timezone.now() + timedelta(days=3)).replace(second=0, microsecond=0)

    def create(self, title="Курстық жұмыс", due=None, remind="60"):
        return self.client.post(
            reverse("deadline_create"), {"title": title, "due_at": local(due or self.due), "remind_before": remind}
        )

    def reminders(self, deadline):
        return OutboxMessage.objects.filter(deadline=deadline, kind=MessageKind.DEADLINE_REMINDER)


class DeadlineAccessTests(Base):
    def setUp(self):
        super().setUp()
        self.create()
        self.mine = Deadline.objects.get(owner=self.owner)
        self.client.force_login(self.other)
        self.client.post(reverse("deadline_create"), {"title": "Бөтен дедлайн", "due_at": local(self.due), "remind_before": ""})
        self.foreign = Deadline.objects.get(owner=self.other)
        self.client.force_login(self.owner)

    def test_list_shows_only_own_deadlines(self):
        response = self.client.get(reverse("deadline_list"))
        self.assertContains(response, "Курстық жұмыс")
        self.assertNotContains(response, "Бөтен дедлайн")

    def test_direct_links_to_foreign_deadline_are_404(self):
        for name, method, data in (
            ("deadline_edit", "get", None),
            ("deadline_edit", "post", {"title": "Ұрланған", "due_at": local(self.due), "remind_before": ""}),
            ("deadline_delete", "get", None),
            ("deadline_delete", "post", {}),
        ):
            with self.subTest(name=name, method=method):
                response = getattr(self.client, method)(reverse(name, args=[self.foreign.pk]), data or {})
                self.assertEqual(response.status_code, 404)
        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.title, "Бөтен дедлайн")

    def test_owner_can_edit_and_delete(self):
        response = self.client.post(
            reverse("deadline_edit", args=[self.mine.pk]), {"title": "Жаңа атау", "due_at": local(self.due), "remind_before": "60"}
        )
        self.assertRedirects(response, reverse("deadline_list"))
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.title, "Жаңа атау")
        self.assertRedirects(self.client.post(reverse("deadline_delete", args=[self.mine.pk])), reverse("deadline_list"))
        self.assertFalse(Deadline.objects.filter(pk=self.mine.pk).exists())

    def test_anonymous_is_sent_to_login(self):
        self.client.logout()
        for url in (reverse("deadline_list"), reverse("deadline_edit", args=[self.mine.pk])):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response["Location"])


class DeadlineFormTests(Base):
    def test_input_is_interpreted_in_almaty_time(self):
        self.create(due=datetime(2031, 1, 15, 10, 0, tzinfo=ALMATY), remind="1440")
        deadline = Deadline.objects.get()
        self.assertEqual(deadline.due_at, datetime(2031, 1, 15, 5, 0, tzinfo=ZoneInfo("UTC")))
        self.assertEqual(deadline.remind_at, datetime(2031, 1, 14, 5, 0, tzinfo=ZoneInfo("UTC")))
        self.assertContains(self.client.get(reverse("deadline_list")), "15.01.2031 10:00")

    def test_past_due_time_is_rejected(self):
        response = self.create(due=timezone.now() - timedelta(hours=1))
        self.assertContains(response, "Болашақтағы уақытты таңдаңыз.")
        self.assertFalse(Deadline.objects.exists())

    def test_reminder_in_the_past_is_rejected(self):
        response = self.create(due=timezone.now() + timedelta(minutes=30), remind="60")
        self.assertContains(response, "Еске салу уақыты өтіп кетті.")
        self.assertFalse(Deadline.objects.exists())

    def test_pages_in_three_languages(self):
        for lang, title in (("kk", "Менің дедлайндарым"), ("ru", "Мои дедлайны"), ("en", "My deadlines")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(reverse("deadline_list"))
                self.assertContains(response, f'<html lang="{lang}">')
                self.assertContains(response, title)


class ReminderTests(Base):
    def test_reminder_is_queued_with_the_change(self):
        self.create()
        deadline = Deadline.objects.get()
        message = self.reminders(deadline).get()
        self.assertEqual((message.status, message.to_email), (MessageStatus.PENDING, "owner@nur.example"))
        self.assertEqual(message.send_after, self.due - timedelta(hours=1))
        self.assertEqual(message.dedupe_key, f"deadline:{deadline.pk}:v1")

    def test_reminder_is_sent_once_at_the_time(self):
        self.create()
        deadline = Deadline.objects.get()
        self.assertEqual(process_outbox(now=deadline.remind_at - timedelta(minutes=1))["sent"], 0)
        self.assertEqual(process_outbox(now=deadline.remind_at)["sent"], 1)
        self.assertEqual(process_outbox(now=deadline.remind_at + timedelta(hours=1))["sent"], 0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["owner@nur.example"])
        self.assertIn("Курстық жұмыс", mail.outbox[0].subject)
        self.assertIn("(Asia/Almaty)", mail.outbox[0].body)

    def test_rescheduled_deadline_sends_only_the_new_reminder(self):
        self.create()
        deadline = Deadline.objects.get()
        old = self.reminders(deadline).get()
        new_due = self.due + timedelta(days=2)
        self.client.post(
            reverse("deadline_edit", args=[deadline.pk]), {"title": "Курстық жұмыс", "due_at": local(new_due), "remind_before": "60"}
        )
        deadline.refresh_from_db()
        old.refresh_from_db()
        self.assertEqual(deadline.version, 2)
        self.assertEqual(old.status, MessageStatus.CANCELLED)
        new = self.reminders(deadline).get(status=MessageStatus.PENDING)
        self.assertEqual(new.send_after, new_due - timedelta(hours=1))

        # Ескі уақыт келді — ештеңе жіберілмейді; жаңа уақытта — бір хат.
        self.assertEqual(process_outbox(now=old.send_after + timedelta(minutes=1))["sent"], 0)
        self.assertEqual(process_outbox(now=new.send_after)["sent"], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(new_due.astimezone(ALMATY).strftime("%d.%m.%Y %H:%M"), mail.outbox[0].body)

    def test_changing_only_the_reminder_interval_reschedules(self):
        self.create(remind="60")
        deadline = Deadline.objects.get()
        self.client.post(
            reverse("deadline_edit", args=[deadline.pk]), {"title": "Курстық жұмыс", "due_at": local(self.due), "remind_before": "1440"}
        )
        statuses = list(self.reminders(deadline).order_by("id").values_list("status", "send_after"))
        self.assertEqual(statuses[0][0], MessageStatus.CANCELLED)
        self.assertEqual(statuses[1], (MessageStatus.PENDING, self.due - timedelta(days=1)))

    def test_title_change_keeps_the_same_reminder(self):
        self.create()
        deadline = Deadline.objects.get()
        self.client.post(
            reverse("deadline_edit", args=[deadline.pk]), {"title": "Атауы өзгерді", "due_at": local(self.due), "remind_before": "60"}
        )
        self.assertEqual(self.reminders(deadline).count(), 1)
        process_outbox(now=self.due)
        self.assertIn("Атауы өзгерді", mail.outbox[0].subject)

    def test_deleted_deadline_sends_nothing(self):
        self.create()
        deadline = Deadline.objects.get()
        message = self.reminders(deadline).get()
        self.client.post(reverse("deadline_delete", args=[deadline.pk]))
        message.refresh_from_db()
        self.assertEqual(message.status, MessageStatus.CANCELLED)
        self.assertEqual(process_outbox(now=self.due)["sent"], 0)
        self.assertEqual(mail.outbox, [])

    def test_removing_the_reminder_cancels_it(self):
        self.create()
        deadline = Deadline.objects.get()
        self.client.post(
            reverse("deadline_edit", args=[deadline.pk]), {"title": "Курстық жұмыс", "due_at": local(self.due), "remind_before": ""}
        )
        self.assertEqual(list(self.reminders(deadline).values_list("status", flat=True)), [MessageStatus.CANCELLED])
        process_outbox(now=self.due)
        self.assertEqual(mail.outbox, [])

    def test_stale_reminder_is_not_sent_even_if_left_pending(self):
        """Қорғаныстың екінші қабаты: ескі нұсқадағы хат кезекте қалса да, жіберу кезінде тексеріледі."""
        self.create()
        deadline = Deadline.objects.get()
        stale = self.reminders(deadline).get()
        Deadline.objects.filter(pk=deadline.pk).update(version=5)
        self.assertEqual(process_outbox(now=stale.send_after)["cancelled"], 1)
        self.assertEqual(mail.outbox, [])

    def test_list_shows_reminder_state(self):
        self.create()
        deadline = Deadline.objects.get()
        self.assertContains(self.client.get(reverse("deadline_list")), "Email еске салғыш:")
        process_outbox(now=deadline.remind_at)
        self.assertContains(self.client.get(reverse("deadline_list")), "Еске салғыш жіберілді")
