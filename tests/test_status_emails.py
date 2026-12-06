"""CS-18 (#30): өтінім мәртебесі өзгергенде авторға email хабарлама (келісіммен, расталған email-ге)."""
import smtplib
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import verification
from accounts.models import Role
from accounts.services import set_status_emails
from campus.models import IssueCategory, Room
from mailer import outbox
from mailer.models import DeliveryAttempt, MessageKind, MessageStatus, OutboxMessage
from tickets import services
from tickets.models import Notification, NotificationKind, Status, TicketHistory

from .helpers import latest_code, make_user

PUBLIC = "https://campusservice.onrender.com"


def confirm_email(user, language="kk"):
    verification.send_code(user, language)
    result = verification.verify_code(user, latest_code(user.email))
    assert result == verification.VerifyResult.OK, result
    # Растау хаты бұл тесттерге қатысы жоқ: кезектен алып тастаймыз.
    OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE).delete()
    user.refresh_from_db()


@override_settings(IT_DUTY_EMAIL="", PUBLIC_BASE_URL=PUBLIC)
class StatusEmailTests(TestCase):
    def setUp(self):
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.admin = make_user(Role.ADMIN)
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example")
        room = Room.objects.get(building__code="C", number="101")
        category = IssueCategory.objects.get(code="computer")
        self.ticket = services.create_ticket(self.student, room, category, "PC-07 қосылмайды")

    def status_emails(self):
        return OutboxMessage.objects.filter(kind=MessageKind.TICKET_STATUS)

    def opt_in(self, language="ru"):
        confirm_email(self.student)
        set_status_emails(self.student, True, language)

    # ----- Келісім -----

    def test_off_by_default(self):
        self.assertFalse(self.student.profile.status_emails)
        confirm_email(self.student)
        services.assign(self.ticket, self.it, self.admin)
        self.assertFalse(self.status_emails().exists())

    def test_with_consent_and_confirmed_email(self):
        self.opt_in("ru")
        services.assign(self.ticket, self.it, self.admin)
        message = self.status_emails().get()
        self.assertEqual((message.to_email, message.language, message.ticket), ("student@nur.example", "ru", self.ticket))

        outbox.process_outbox()
        self.assertEqual(self.status_emails().get().status, MessageStatus.SENT)
        [email] = [m for m in mail.outbox if m.to == ["student@nur.example"]]
        self.assertEqual(email.to, ["student@nur.example"])
        self.assertIn(self.ticket.number, email.subject)
        self.assertIn("Назначена", email.subject + email.body)
        self.assertIn(f"{PUBLIC}/requests/{self.ticket.pk}/", email.body)
        self.assertIn("Статус вашей заявки", email.body)

    def test_each_status_change_by_staff_sends_one_email(self):
        self.opt_in("en")
        services.assign(self.ticket, self.it, self.admin)
        services.start(self.ticket, self.it)
        services.solve(self.ticket, self.it, "Кабель ауыстырылды")
        statuses = list(self.status_emails().order_by("id").values_list("payload__status", flat=True))
        self.assertEqual(statuses, [Status.ASSIGNED, Status.IN_PROGRESS, Status.SOLVED])

    # ----- Тек нақты мәртебе өзгерісі (old_status != new_status) -----

    def test_reassignment_without_status_change_sends_no_status_email(self):
        self.opt_in()
        it2 = make_user(Role.IT_SPECIALIST, email="it2@nur.example")
        services.assign(self.ticket, self.it, self.admin)  # new -> assigned: хат
        services.assign(self.ticket, it2, self.admin)  # assigned -> assigned: хат жоқ
        services.start(self.ticket, it2)
        services.reassign_open(self.ticket, self.it, self.admin)  # in_progress, тек маман ауысты: хат жоқ
        statuses = list(self.status_emails().order_by("id").values_list("payload__status", flat=True))
        self.assertEqual(statuses, [Status.ASSIGNED, Status.IN_PROGRESS])
        # Жүйе ішіндегі ереже бұрынғыдай: assign() авторға хабарлама жасайды, reassign_open() — жоқ.
        self.assertEqual(
            Notification.objects.filter(recipient=self.student, kind=NotificationKind.STATUS).count(), 3
        )

    def solved_ticket(self):
        services.assign(self.ticket, self.it, self.admin)
        services.start(self.ticket, self.it)
        services.solve(self.ticket, self.it, "Кабель ауыстырылды")
        return self.status_emails().count()

    def test_author_closing_the_request_gets_status_email(self):
        self.opt_in("en")
        before = self.solved_ticket()
        notifications = Notification.objects.filter(recipient=self.student).count()
        services.confirm(self.ticket, self.student)
        message = self.status_emails().latest("id")
        self.assertEqual(self.status_emails().count(), before + 1)
        self.assertEqual((message.to_email, message.payload["status"]), ("student@nur.example", Status.CLOSED))
        outbox.process_outbox()
        [email] = [m for m in mail.outbox if m.to == ["student@nur.example"] and "Closed" in m.subject]
        self.assertIn(self.ticket.number, email.subject)
        # Жүйе ішіндегі ереже өзгермейді: автор өз әрекеті туралы хабарлама алмайды, маман алады.
        self.assertEqual(Notification.objects.filter(recipient=self.student).count(), notifications)
        self.assertTrue(Notification.objects.filter(recipient=self.it, kind=NotificationKind.STATUS).exists())

    def test_author_reopening_the_request_gets_status_email(self):
        self.opt_in("en")
        before = self.solved_ticket()
        notifications = Notification.objects.filter(recipient=self.student).count()
        services.reopen(self.ticket, self.student, "Әлі жұмыс істемейді")
        message = self.status_emails().latest("id")
        self.assertEqual(self.status_emails().count(), before + 1)
        self.assertEqual(message.payload["status"], Status.IN_PROGRESS)
        self.assertEqual(Notification.objects.filter(recipient=self.student).count(), notifications)
        self.assertTrue(Notification.objects.filter(recipient=self.it, kind=NotificationKind.REOPENED).exists())

    def test_author_close_and_reopen_need_consent_and_confirmed_email(self):
        set_status_emails(self.student, True, "kk")  # келісім бар, email расталмаған
        self.solved_ticket()
        services.reopen(self.ticket, self.student, "Әлі жұмыс істемейді")
        services.solve(self.ticket, self.it, "Қайта тексерілді")
        services.confirm(self.ticket, self.student)
        self.assertFalse(self.status_emails().exists())

        ticket2 = services.create_ticket(self.student, self.ticket.room, self.ticket.category, "Проектор")
        confirm_email(self.student)
        set_status_emails(self.student, False)  # email расталған, келісім жоқ
        self.ticket = ticket2
        self.solved_ticket()
        services.confirm(ticket2, self.student)
        self.assertFalse(self.status_emails().exists())

    def test_only_the_author_gets_status_emails(self):
        confirm_email(self.it)
        set_status_emails(self.it, True, "kk")
        self.opt_in()
        services.assign(self.ticket, self.it, self.admin)
        self.assertEqual(list(self.status_emails().values_list("to_email", flat=True)), ["student@nur.example"])

    def test_without_consent_no_email_but_site_notification(self):
        confirm_email(self.student)
        set_status_emails(self.student, False)
        services.assign(self.ticket, self.it, self.admin)
        self.assertFalse(self.status_emails().exists())
        self.assertTrue(
            Notification.objects.filter(recipient=self.student, ticket=self.ticket, kind=NotificationKind.STATUS).exists()
        )

    def test_unconfirmed_email_no_email_but_site_notification(self):
        set_status_emails(self.student, True, "kk")
        services.assign(self.ticket, self.it, self.admin)
        self.assertFalse(self.status_emails().exists())
        self.assertTrue(Notification.objects.filter(recipient=self.student, kind=NotificationKind.STATUS).exists())

    def test_changed_email_needs_new_confirmation(self):
        self.opt_in()
        self.student.email = "new@nur.example"
        self.student.save()
        services.assign(self.ticket, self.it, self.admin)
        self.assertFalse(self.status_emails().exists())

    def test_consent_withdrawn_before_sending_cancels_email(self):
        self.opt_in()
        services.assign(self.ticket, self.it, self.admin)
        set_status_emails(self.student, False)
        self.assertEqual(outbox.process_outbox()["cancelled"], 1)
        self.assertEqual(self.status_emails().get().status, MessageStatus.CANCELLED)
        self.assertFalse([m for m in mail.outbox if m.to == ["student@nur.example"]])

    # ----- Қайта өңдеу -----

    def test_repeated_event_processing_sends_once(self):
        self.opt_in()
        services.assign(self.ticket, self.it, self.admin)
        entry = TicketHistory.objects.filter(ticket=self.ticket).latest("id")
        services._notify_author_status(entry)  # сол оқиға қайта өңделді
        services._notify_author_status(entry)
        self.assertEqual(self.status_emails().count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.student, event_id=f"history:{entry.pk}").count(), 1)
        for _ in range(3):
            outbox.process_outbox()
        self.assertEqual(len([m for m in mail.outbox if m.to == ["student@nur.example"]]), 1)

    def test_repeated_http_action_sends_once(self):
        self.opt_in()
        services.assign(self.ticket, self.it, self.admin)
        self.client.force_login(self.it)
        url = reverse("ticket_start", args=[self.ticket.pk])
        self.client.post(url)
        self.assertEqual(self.client.post(url).status_code, 422)
        self.assertEqual(self.status_emails().filter(payload__status=Status.IN_PROGRESS).count(), 1)

    # ----- SMTP сбойы -----

    def test_smtp_failure_keeps_new_status_and_retries_three_times(self):
        self.opt_in()
        now = timezone.now()
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=smtplib.SMTPServerDisconnected("down")):
            services.assign(self.ticket, self.it, self.admin)
            self.ticket.refresh_from_db()
            self.assertEqual(self.ticket.status, Status.ASSIGNED)
            with self.assertLogs("mailer", "INFO") as logs:
                for step in range(6):
                    outbox.process_outbox(now=now + timedelta(hours=step))
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Status.ASSIGNED)  # мәртебе сақталды
        message = self.status_emails().get()
        self.assertEqual((message.status, message.attempts), (MessageStatus.FAILED, 4))  # 1 + 3 қайталау
        self.assertEqual(DeliveryAttempt.objects.filter(message=message, success=False).count(), 4)
        self.assertIn("SMTPServerDisconnected", message.last_error)
        self.assertTrue(any("failed permanently" in line for line in logs.output))

    def test_smtp_recovers_on_retry(self):
        self.opt_in()
        services.assign(self.ticket, self.it, self.admin)
        OutboxMessage.objects.exclude(kind=MessageKind.TICKET_STATUS).delete()
        now = timezone.now()
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=TimeoutError("timed out")):
            self.assertEqual(outbox.process_outbox(now=now)["retry"], 1)
        self.assertEqual(outbox.process_outbox(now=now + timedelta(minutes=2))["sent"], 1)
        self.assertEqual(self.status_emails().get().status, MessageStatus.SENT)


@override_settings(IT_DUTY_EMAIL="", PUBLIC_BASE_URL=PUBLIC)
class StatusEmailLinkTests(TestCase):
    def test_link_requires_sign_in_and_access(self):
        student = make_user(Role.STUDENT, email="student@nur.example")
        room = Room.objects.get(building__code="C", number="101")
        ticket = services.create_ticket(student, room, IssueCategory.objects.get(code="computer"), "Проектор")
        path = f"/requests/{ticket.pk}/"
        self.assertIn(reverse("login"), self.client.get(path)["Location"])
        self.client.force_login(make_user(Role.STUDENT, email="other@nur.example"))
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(student)
        self.assertEqual(self.client.get(path).status_code, 200)


class ProfileSettingTests(TestCase):
    def setUp(self):
        self.user = make_user(Role.STUDENT, email="student@nur.example")
        self.client.force_login(self.user)

    def test_profile_shows_unchecked_setting(self):
        response = self.client.get(reverse("profile_edit"))
        self.assertContains(response, 'name="status_emails"')
        self.assertNotContains(response, 'name="status_emails" id="id_status_emails" aria-describedby="status-emails-help" checked')
        self.assertContains(response, reverse("status_emails_update"))

    def test_turn_on_and_off(self):
        url = reverse("status_emails_update")
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        response = self.client.post(url, {"status_emails": "on"})
        self.assertRedirects(response, reverse("profile_edit"))
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.status_emails)
        self.assertIsNotNone(self.user.profile.status_emails_changed_at)
        self.assertEqual(self.user.profile.status_emails_language, "ru")  # хат тілі — қосқан кездегі тіл
        # Email расталмаған: ескерту көрсетіледі, хат жіберілмейді.
        self.assertFalse(self.user.profile.wants_status_emails)
        self.assertContains(self.client.get(reverse("profile_edit")), "checked")

        self.client.post(url, {})
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.status_emails)

    def test_get_is_not_allowed_and_guest_is_redirected(self):
        url = reverse("status_emails_update")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.logout()
        self.assertIn(reverse("login"), self.client.post(url, {"status_emails": "on"})["Location"])

    def test_setting_is_translated(self):
        for lang, text in (("kk", "Email хабарламалары"), ("ru", "Уведомления по email"), ("en", "Email notifications")):
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
            self.assertContains(self.client.get(reverse("profile_edit")), text)
