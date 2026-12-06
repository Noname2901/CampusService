"""7-кезең: студенттер қауымдастығы — ортақ чат және достар (product-plan.md, 4.4).

Хабарламаларды сақтау мерзімі әлі шешілмеген (product-plan.md, 9-бөлім, 3-сұрақ):
автоматты жою әдейі жоқ.
"""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Greatest, Least
from django.utils.translation import gettext_lazy as _

MESSAGE_MAX_LENGTH = 1000


class ChatMessage(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_messages")
    text = models.TextField(max_length=MESSAGE_MAX_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    is_hidden = models.BooleanField(default=False)
    hidden_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    hidden_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = _("chat message")
        verbose_name_plural = _("chat messages")

    def __str__(self):
        return f"#{self.pk} {self.author_id}: {self.text[:40]}"


class RulesAcceptance(models.Model):
    """Студенттің қауымдастық ережелерін қабылдауы: нұсқа және уақыт. Тек community.rules.accept арқылы."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_rules")
    version = models.PositiveSmallIntegerField(_("rules version"))
    accepted_at = models.DateTimeField(_("accepted at"), auto_now_add=True)

    class Meta:
        ordering = ["-accepted_at", "-id"]
        verbose_name = _("rules acceptance")
        verbose_name_plural = _("rules acceptances")
        constraints = [models.UniqueConstraint(fields=["user", "version"], name="one_acceptance_per_rules_version")]

    def __str__(self):
        return f"{self.user_id} v{self.version}"


class MessageReport(models.Model):
    """Студенттің хабарламаға шағымы. Бір студент бір хабарламаға бір рет шағымданады."""

    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("message report")
        verbose_name_plural = _("message reports")
        constraints = [models.UniqueConstraint(fields=["message", "reporter"], name="one_report_per_student")]


class ModerationAction(models.TextChoices):
    HIDE = "hide", _("Hidden")
    RESTORE = "restore", _("Restored")


class ModerationLog(models.Model):
    """Модерация аудиті (NFR-07): кім, қашан, қай хабарламаны жасырды не қайтарды. Өзгертілмейді."""

    message = models.ForeignKey(ChatMessage, on_delete=models.PROTECT, related_name="moderation_log")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    action = models.CharField(max_length=10, choices=ModerationAction.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("moderation action")
        verbose_name_plural = _("moderation actions")


class FriendStatus(models.TextChoices):
    PENDING = "pending", _("Pending")
    ACCEPTED = "accepted", _("Accepted")
    DECLINED = "declined", _("Declined")


class FriendRequest(models.Model):
    from_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friend_requests_sent")
    to_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friend_requests_received")
    status = models.CharField(max_length=10, choices=FriendStatus.choices, default=FriendStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("friend request")
        verbose_name_plural = _("friend requests")
        constraints = [
            models.CheckConstraint(condition=~Q(from_user=models.F("to_user")), name="no_friend_request_to_self"),
            # Бір жұпқа (бағытына қарамастан) бір ғана ашық сұрау немесе бір достық.
            models.UniqueConstraint(
                Least("from_user", "to_user"),
                Greatest("from_user", "to_user"),
                condition=Q(status__in=["pending", "accepted"]),
                name="one_open_request_or_friendship_per_pair",
            ),
        ]
