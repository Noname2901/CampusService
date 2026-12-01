from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Role(models.TextChoices):
    """CampusService рөлдері (product-plan.md, 2-бөлім)."""

    STUDENT = "student", _("Student")
    TEACHER = "teacher", _("Teacher")
    IT_SPECIALIST = "it_specialist", _("IT specialist")
    ADMIN = "admin", _("Administrator")


class Profile(models.Model):
    """Пайдаланушының рөлі.

    Тіркелген кезде рөл әрқашан «студент». Басқа рөлдерді тек әкімші
    `accounts.services.set_role` арқылы береді.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)

    class Meta:
        verbose_name = _("profile")
        verbose_name_plural = _("profiles")

    def __str__(self):
        return f"{self.user.get_username()} ({self.get_role_display()})"


class RoleChange(models.Model):
    """Рөл өзгерістерінің аудиті (NFR-07): кім, қашан, ескі және жаңа мән."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="role_changes"
    )
    old_role = models.CharField(max_length=20, choices=Role.choices)
    new_role = models.CharField(max_length=20, choices=Role.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="role_changes_made",
        help_text=_("Empty when the change was made from the server command line."),
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at", "-id"]
        verbose_name = _("role change")
        verbose_name_plural = _("role changes")

    def __str__(self):
        return f"{self.user.get_username()}: {self.old_role} → {self.new_role}"


class LoginThrottle(models.Model):
    """Кіру әрекеттерінің есептегіші (accounts/throttle.py).

    key — қамту аймағы мен email/IP мәнінің SHA-256 хэші; ашық дерек сақталмайды.
    """

    key = models.CharField(max_length=64, unique=True)
    scope = models.CharField(max_length=20)
    failures = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("login throttle")
        verbose_name_plural = _("login throttles")
        indexes = [models.Index(fields=["updated_at"])]
