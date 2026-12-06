"""Email outbox (6-кезең, CS-18 инфрақұрылымы).

Хат оқиғаны тудырған өзгеріспен бір транзакцияда кезекке жазылады (transactional outbox),
ал жіберуді бөлек өңдеуші орындайды. Пошта сервері істемесе де, өтінім мен тағайындау сақталады.
"""
from django.db import models
from django.utils.translation import gettext_lazy as _


class MessageKind(models.TextChoices):
    TICKET_CREATED = "ticket_created", _("New request for the IT duty service")
    TICKET_ASSIGNED = "ticket_assigned", _("Request assigned to a specialist")
    DEADLINE_REMINDER = "deadline_reminder", _("Deadline reminder")
    EMAIL_CODE = "email_code", _("Email confirmation code")
    TICKET_STATUS = "ticket_status", _("Request status changed")
    PASSWORD_RESET = "password_reset", _("Password reset link")


class MessageStatus(models.TextChoices):
    PENDING = "pending", _("Pending")
    SENDING = "sending", _("Sending")
    SENT = "sent", _("Sent")
    FAILED = "failed", _("Failed")
    CANCELLED = "cancelled", _("Cancelled")


class OutboxMessage(models.Model):
    kind = models.CharField(max_length=30, choices=MessageKind.choices)
    # Бір оқиғаға бір хат: қайта сақтау немесе қайта іске қосу көшірме жасамайды.
    dedupe_key = models.CharField(max_length=120, unique=True)
    to_email = models.EmailField()
    language = models.CharField(max_length=10, blank=True)
    # Хат мәтінін құрастыруға қажет деректер (нөмір, аудитория, сілтеме, дедлайн атауы...).
    payload = models.JSONField(default=dict)
    ticket = models.ForeignKey(
        "tickets.Ticket", on_delete=models.SET_NULL, null=True, blank=True, related_name="outbox_messages"
    )
    deadline = models.ForeignKey(
        "deadlines.Deadline", on_delete=models.SET_NULL, null=True, blank=True, related_name="outbox_messages"
    )
    # Дедлайн нұсқасы: ауыстырылған дедлайнның ескі еске салғышы жіберілмейді.
    deadline_version = models.PositiveIntegerField(null=True, blank=True)

    status = models.CharField(max_length=12, choices=MessageStatus.choices, default=MessageStatus.PENDING)
    send_after = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("outgoing email")
        verbose_name_plural = _("outgoing emails")
        indexes = [models.Index(fields=["status", "send_after"])]

    def __str__(self):
        return f"{self.kind} → {self.to_email} ({self.status})"


class DeliveryAttempt(models.Model):
    """Әр жіберу әрекетінің журналы (NFR-15, CS-18): нәтиже және қате мәтіні (құпиясыз)."""

    message = models.ForeignKey(OutboxMessage, on_delete=models.CASCADE, related_name="delivery_attempts")
    attempted_at = models.DateTimeField(auto_now_add=True)
    success = models.BooleanField()
    error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["attempted_at", "id"]
        verbose_name = _("delivery attempt")
        verbose_name_plural = _("delivery attempts")
