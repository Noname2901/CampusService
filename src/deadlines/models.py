"""Жеке дедлайндар (product-plan.md, 4.3; 6-кезең). Тек иесіне көрінеді."""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Reminder(models.IntegerChoices):
    """Мерзімнен қанша минут бұрын еске салу. Бос (None) — еске салғышсыз."""

    AT_DUE = 0, _("At the due time")
    MIN_15 = 15, _("15 minutes before")
    HOUR_1 = 60, _("1 hour before")
    HOUR_3 = 180, _("3 hours before")
    DAY_1 = 1440, _("1 day before")
    DAY_2 = 2880, _("2 days before")


class Deadline(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="deadlines")
    title = models.CharField(_("title"), max_length=200)
    due_at = models.DateTimeField(_("due"))
    remind_before = models.PositiveIntegerField(_("reminder"), choices=Reminder.choices, null=True, blank=True)
    # Еске салу уақыты (due_at − remind_before); outbox хатының send_after мәні.
    remind_at = models.DateTimeField(null=True, blank=True)
    # Мерзім немесе еске салу уақыты өзгерген сайын өседі; ескі хаттар жіберілмейді.
    version = models.PositiveIntegerField(default=1)
    # Еске салғыш хаттың тілі (иесі сақтаған кездегі интерфейс тілі).
    language = models.CharField(max_length=10, default="kk")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["due_at", "id"]
        verbose_name = _("deadline")
        verbose_name_plural = _("deadlines")
        indexes = [models.Index(fields=["owner", "due_at"])]

    def __str__(self):
        return self.title
