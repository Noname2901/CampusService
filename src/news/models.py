"""«Кампус жаңалықтары» (бірінші нұсқа): хабарландырулар мен іс-шаралар.

Жазбаны тек әкімші жасайды және өзгертеді (news.services арқылы). Жалпыға тек «жарияланған»
жазбалар көрінеді; жоба және жариялаудан алынған жазбалар қонаққа да, студентке де жабық (404).
"""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

TITLE_MAX = 150
BODY_MAX = 4000
LOCATION_MAX = 150


class NewsKind(models.TextChoices):
    ANNOUNCEMENT = "announcement", _("Announcement")
    EVENT = "event", _("Event")


class NewsStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    PUBLISHED = "published", _("Published")
    UNPUBLISHED = "unpublished", _("Unpublished")


class NewsItem(models.Model):
    kind = models.CharField(_("type"), max_length=20, choices=NewsKind.choices)
    title = models.CharField(_("title"), max_length=TITLE_MAX)
    body = models.TextField(_("text"), max_length=BODY_MAX)
    # Тек іс-шара үшін. Дерекқорда UTC, енгізу мен көрсету — жоба уақыт белдеуінде (TIME_ZONE).
    starts_at = models.DateTimeField(_("starts at"), null=True, blank=True)
    location = models.CharField(_("location"), max_length=LOCATION_MAX, blank=True, default="")
    status = models.CharField(_("status"), max_length=12, choices=NewsStatus.choices, default=NewsStatus.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        verbose_name = _("news item")
        verbose_name_plural = _("news items")
        indexes = [
            models.Index(fields=["status", "kind", "published_at"]),
            models.Index(fields=["status", "kind", "starts_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind="announcement") | models.Q(starts_at__isnull=False),
                name="news_event_has_start",
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def is_event(self):
        return self.kind == NewsKind.EVENT

    @property
    def is_published(self):
        return self.status == NewsStatus.PUBLISHED
