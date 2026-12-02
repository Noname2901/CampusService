"""6-кезең: өтінімдер бойынша хаттар, outbox, қайталау, көшірмеден қорғау және журнал."""
import smtplib
import threading
import time
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from campus.models import IssueCategory, Room
from mailer import outbox, worker
from mailer.models import DeliveryAttempt, MessageKind, MessageStatus, OutboxMessage
from tickets import services
from tickets.models import Notification
from tickets.services import TransitionError

from .helpers import make_user

DUTY = "it-duty@nur.example"
PUBLIC = "https://campusservice.onrender.com"


@override_settings(IT_DUTY_EMAIL=DUTY, PUBLIC_BASE_URL=PUBLIC)
class TicketEmailTests(TestCase):
    def setUp(self):
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.admin = make_user(Role.ADMIN)
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example")
        self.it2 = make_user(Role.IT_SPECIALIST, email="it2@nur.example")
        self.room = Room.objects.get(building__code="C", number="101")
        self.category = IssueCategory.objects.get(code="computer")

    def new_ticket(self):
        return services.create_ticket(self.student, self.room, self.category, "PC-07 қосылмайды")

    def test_new_request_goes_to_the_duty_address(self):
        ticket = self.new_ticket()
        message = OutboxMessage.objects.get(kind=MessageKind.TICKET_CREATED)
        self.assertEqual((message.to_email, message.ticket, message.status), (DUTY, ticket, MessageStatus.PENDING))

        self.assertEqual(outbox.process_outbox()["sent"], 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [DUTY])
        self.assertIn(ticket.number, email.subject)
        self.assertIn("C-101", email.subject)
        url = f"{PUBLIC}/requests/{ticket.pk}/"
        self.assertIn(url, email.body)
        # Үш тілде: kk, ru, en.
        for text in ("жаңа", "Поступила новая заявка", "A new request"):
            self.assertIn(text, email.body)

    def test_link_opens_with_access_rules(self):
        ticket = self.new_ticket()
        path = f"/requests/{ticket.pk}/"
        self.assertIn(reverse("login"), self.client.get(path)["Location"])
        self.client.force_login(make_user(Role.STUDENT, email="stranger@nur.example"))
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(self.it)
        self.assertEqual(self.client.get(path).status_code, 200)

    def test_no_duty_address_no_email(self):
        with self.settings(IT_DUTY_EMAIL=""):
            self.new_ticket()
        self.assertFalse(OutboxMessage.objects.exists())

    def test_assignment_emails_the_specialist_once(self):
        ticket = self.new_ticket()
        services.assign(ticket, self.it, self.admin)
        with self.assertRaises(TransitionError):
            services.assign(ticket, self.it, self.admin)  # сол маманды қайта сақтау
        assigned = OutboxMessage.objects.filter(kind=MessageKind.TICKET_ASSIGNED)
        self.assertEqual(list(assigned.values_list("to_email", flat=True)), ["it@nur.example"])

        outbox.process_outbox()
        outbox.process_outbox()
        to_it = [m for m in mail.outbox if m.to == ["it@nur.example"]]
        self.assertEqual(len(to_it), 1)
        self.assertIn(ticket.number, to_it[0].subject)
        self.assertIn(f"{PUBLIC}/requests/{ticket.pk}/", to_it[0].body)

    def test_reassignment_emails_the_new_specialist(self):
        ticket = self.new_ticket()
        services.assign(ticket, self.it, self.admin)
        services.assign(ticket, self.it2, self.admin)
        outbox.process_outbox()
        recipients = sorted(m.to[0] for m in mail.outbox if m.to != [DUTY])
        self.assertEqual(recipients, ["it2@nur.example", "it@nur.example"])

    def test_http_assign_twice_creates_one_email(self):
        ticket = self.new_ticket()
        self.client.force_login(self.admin)
        url = reverse("ticket_assign", args=[ticket.pk])
        self.client.post(url, {"specialist": self.it.pk})
        self.assertEqual(self.client.post(url, {"specialist": self.it.pk}).status_code, 422)
        self.assertEqual(OutboxMessage.objects.filter(kind=MessageKind.TICKET_ASSIGNED).count(), 1)

    def test_in_site_notifications_are_kept(self):
        ticket = self.new_ticket()
        services.assign(ticket, self.it, self.admin)
        self.assertTrue(Notification.objects.filter(recipient=self.student, ticket=ticket).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.it, ticket=ticket).exists())

    def test_mail_failure_does_not_block_ticket_or_assignment(self):
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=smtplib.SMTPServerDisconnected("down")):
            ticket = self.new_ticket()
            services.assign(ticket, self.it, self.admin)
            outbox.process_outbox()
        ticket.refresh_from_db()
        self.assertEqual(ticket.assignee, self.it)
        self.assertEqual(set(OutboxMessage.objects.values_list("status", flat=True)), {MessageStatus.PENDING})


class DeliveryTests(TestCase):
    def queue(self, key="k1", to="user@nur.example"):
        return outbox.enqueue(MessageKind.TICKET_CREATED, to, key, payload={"number": "NUR-2026-00001", "room": "C-101", "url": "u"})

    def test_same_event_is_queued_once(self):
        first = self.queue()
        second = self.queue()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(OutboxMessage.objects.count(), 1)

    def test_repeated_runs_do_not_resend(self):
        self.queue()
        for _ in range(3):
            outbox.process_outbox()
        self.assertEqual(len(mail.outbox), 1)

    def test_temporary_error_is_retried(self):
        message = self.queue()
        now = timezone.now()
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=smtplib.SMTPServerDisconnected("Connection lost")):
            self.assertEqual(outbox.process_outbox(now=now)["retry"], 1)
        message.refresh_from_db()
        self.assertEqual((message.status, message.attempts), (MessageStatus.PENDING, 1))
        self.assertEqual(message.send_after, now + timedelta(minutes=1))
        self.assertIn("SMTPServerDisconnected", message.last_error)
        # Қайталау уақытына дейін жіберілмейді.
        self.assertEqual(outbox.process_outbox(now=now + timedelta(seconds=30))["sent"], 0)

        self.assertEqual(outbox.process_outbox(now=now + timedelta(minutes=2))["sent"], 1)
        message.refresh_from_db()
        self.assertEqual((message.status, message.attempts, message.last_error), (MessageStatus.SENT, 2, ""))
        self.assertEqual(list(message.delivery_attempts.values_list("success", flat=True)), [False, True])

    def test_gives_up_after_three_retries(self):
        message = self.queue()
        now = timezone.now()
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=TimeoutError("timed out")):
            for step in range(6):
                outbox.process_outbox(now=now + timedelta(hours=step))
        message.refresh_from_db()
        self.assertEqual((message.status, message.attempts), (MessageStatus.FAILED, 4))
        self.assertEqual(DeliveryAttempt.objects.filter(message=message).count(), 4)

    def test_permanent_error_is_not_retried(self):
        message = self.queue()
        error = smtplib.SMTPRecipientsRefused({"user@nur.example": (550, b"No such user")})
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=error):
            self.assertEqual(outbox.process_outbox()["failed"], 1)
        message.refresh_from_db()
        self.assertEqual((message.status, message.attempts), (MessageStatus.FAILED, 1))

    @override_settings(EMAIL_HOST_PASSWORD="super-secret-password")
    def test_log_has_no_secrets(self):
        message = self.queue()
        error = smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=error):
            outbox.process_outbox()
        message.refresh_from_db()
        self.assertIn("SMTPAuthenticationError", message.last_error)
        self.assertNotIn("super-secret-password", message.last_error)
        self.assertNotIn("super-secret-password", message.delivery_attempts.get().error)

    def test_crashed_worker_lock_expires(self):
        message = self.queue()
        OutboxMessage.objects.filter(pk=message.pk).update(
            status=MessageStatus.SENDING, locked_until=timezone.now() - timedelta(seconds=1), attempts=1
        )
        self.assertEqual(outbox.process_outbox()["sent"], 1)

    def test_active_lock_is_respected(self):
        message = self.queue()
        OutboxMessage.objects.filter(pk=message.pk).update(
            status=MessageStatus.SENDING, locked_until=timezone.now() + timedelta(minutes=5)
        )
        self.assertEqual(outbox.process_outbox()["sent"], 0)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="")
    def test_unconfigured_smtp_keeps_messages_queued(self):
        message = self.queue()
        self.assertEqual(outbox.process_outbox(), {"sent": 0, "retry": 0, "failed": 0, "cancelled": 0})
        message.refresh_from_db()
        self.assertEqual((message.status, message.attempts), (MessageStatus.PENDING, 0))

    def test_requeue_and_stats_command(self):
        message = self.queue()
        OutboxMessage.objects.filter(pk=message.pk).update(status=MessageStatus.FAILED, attempts=4)
        out = StringIO()
        call_command("send_outbox", requeue_failed=True, stdout=out)
        message.refresh_from_db()
        self.assertEqual(message.status, MessageStatus.SENT)
        out = StringIO()
        call_command("send_outbox", stats=True, stdout=out)
        self.assertIn('"sent": 1', out.getvalue())

    def test_worker_is_off_unless_enabled(self):
        with self.settings(OUTBOX_WORKER=False), mock.patch("threading.Thread") as thread:
            self.assertFalse(worker.start_background_worker())
            thread.assert_not_called()


class ParallelDeliveryTests(TransactionTestCase):
    """Екі өңдеуші бір уақытта: әр хат дәл бір рет жіберіледі (SELECT … FOR UPDATE SKIP LOCKED)."""

    def test_two_workers_send_each_message_once(self):
        for n in range(12):
            outbox.enqueue(MessageKind.TICKET_CREATED, f"user{n}@nur.example", f"key-{n}", payload={"number": f"N{n}", "room": "C-101", "url": "u"})

        original_send = mail.EmailMessage.send

        def slow_send(self, *args, **kwargs):
            time.sleep(0.05)
            return original_send(self, *args, **kwargs)

        barrier = threading.Barrier(2)
        errors = []

        def run():
            try:
                barrier.wait()
                outbox.process_outbox(batch=12)
            except Exception as error:  # noqa: BLE001
                errors.append(error)
            finally:
                connection.close()

        with mock.patch.object(mail.EmailMessage, "send", slow_send):
            threads = [threading.Thread(target=run) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        self.assertEqual(errors, [])
        recipients = [m.to[0] for m in mail.outbox]
        self.assertEqual(len(recipients), 12)
        self.assertEqual(len(set(recipients)), 12)
        self.assertEqual(OutboxMessage.objects.filter(status=MessageStatus.SENT).count(), 12)
        self.assertEqual(DeliveryAttempt.objects.count(), 12)
