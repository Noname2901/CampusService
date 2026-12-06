from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .profile import NICKNAME_MAX, avatar_storage, avatar_upload_to, nickname_key


class Role(models.TextChoices):
    """CampusService рөлдері (product-plan.md, 2-бөлім)."""

    STUDENT = "student", _("Student")
    TEACHER = "teacher", _("Teacher")
    IT_SPECIALIST = "it_specialist", _("IT specialist")
    ADMIN = "admin", _("Administrator")


class AccountStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    BLOCKED = "blocked", _("Blocked")
    CLOSED = "closed", _("Closed")


class Profile(models.Model):
    """Пайдаланушының рөлі.

    Тіркелген кезде рөл әрқашан «студент». Басқа рөлдерді тек әкімші
    `accounts.services.set_role` арқылы береді.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    # Тек accounts.services арқылы өзгереді (block_account / unblock_account / close_account).
    status = models.CharField(_("account status"), max_length=10, choices=AccountStatus.choices, default=AccountStatus.ACTIVE)
    # Міндетті емес никнейм (қауымдастықта аты-жөнінің орнына көрсетіледі).
    nickname = models.CharField(_("nickname"), max_length=NICKNAME_MAX, blank=True, default="")
    # Бірегейлік кілті: Unicode NFKC + casefold. Бос никнейм — NULL (бірнеше пайдаланушыға рұқсат).
    nickname_key = models.CharField(max_length=NICKNAME_MAX * 3, null=True, blank=True, editable=False)
    avatar = models.FileField(
        _("avatar"), upload_to=avatar_upload_to, storage=avatar_storage, blank=True, default="", max_length=200
    )
    # Email растау (3-кезең). Жаңа тіркелуде required=True: код енгізілгенше кіруге болмайды.
    # Бұрынғы аккаунттарда required=False — кіру бұрынғыдай, растау профильден өз еркімен.
    # Тек accounts.verification арқылы өзгереді.
    email_verification_required = models.BooleanField(default=False, editable=False)
    email_verified_at = models.DateTimeField(_("email verified at"), null=True, blank=True, editable=False)
    # Расталған мекенжай: email кейін өзгерсе, растау ескі мекенжайға ғана қатысты болып қалады.
    verified_email = models.EmailField(max_length=254, blank=True, default="", editable=False)
    # CS-18: өтінім мәртебесі өзгергенде email хабарлама. Әдепкі — өшірулі (келісім жоқ).
    # Тек accounts.services.set_status_emails арқылы өзгереді; келісім уақыты мен хат тілі сақталады.
    status_emails = models.BooleanField(_("status emails"), default=False, editable=False)
    status_emails_changed_at = models.DateTimeField(null=True, blank=True, editable=False)
    status_emails_language = models.CharField(max_length=10, blank=True, default="", editable=False)

    @property
    def email_verified(self):
        return bool(self.email_verified_at) and self.verified_email == self.user.email

    @property
    def wants_status_emails(self):
        """CS-18: хат тек келісім берілген және email расталған кезде жіберіледі."""
        return self.status_emails and self.email_verified

    class Meta:
        verbose_name = _("profile")
        verbose_name_plural = _("profiles")
        constraints = [
            models.UniqueConstraint(fields=["nickname_key"], name="unique_nickname_key"),
            # Кілт тек бос емес никнеймге болады және бос жол болмайды.
            models.CheckConstraint(
                condition=(models.Q(nickname="", nickname_key__isnull=True) | (~models.Q(nickname="") & ~models.Q(nickname_key=""))),
                name="nickname_key_matches_nickname",
            ),
        ]

    def save(self, *args, **kwargs):
        self.nickname_key = nickname_key(self.nickname)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "nickname" in update_fields:
            kwargs["update_fields"] = set(update_fields) | {"nickname_key"}
        super().save(*args, **kwargs)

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


class AccountActionKind(models.TextChoices):
    BLOCK = "block", _("Blocked")
    UNBLOCK = "unblock", _("Unblocked")
    CLOSE = "close", _("Closed")
    PASSWORD_RESET = "pwd_reset", _("Password reset link sent")


class AccountAction(models.Model):
    """Аккаунтты бұғаттау, бұғаттан шығару және жабу аудиті (NFR-07): кім, кімге, қашан, не, себебі.

    Тек қосылады; өзгертілмейді және жойылмайды. Жабылғанда email босатылады, сондықтан
    аудитте сол сәттегі email мен аты-жөні сақталады.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="account_actions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="account_actions_made")
    action = models.CharField(max_length=10, choices=AccountActionKind.choices)
    reason = models.TextField(blank=True, max_length=500)
    email_snapshot = models.EmailField(max_length=254)
    name_snapshot = models.CharField(max_length=300, blank=True)
    role_snapshot = models.CharField(max_length=20, choices=Role.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("account action")
        verbose_name_plural = _("account actions")

    def __str__(self):
        return f"{self.email_snapshot}: {self.action}"


class EmailCode(models.Model):
    """Email растау коды. Кодтың өзі сақталмайды — тек HMAC-SHA256 хэші (accounts/verification.py)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_codes")
    email = models.EmailField(max_length=254)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    # Пайдаланылған, жаңасымен ауыстырылған не әрекеттері біткен код қайта жарамайды.
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("email code")
        verbose_name_plural = _("email codes")
        indexes = [models.Index(fields=["user", "created_at"])]

    def __str__(self):
        return f"{self.email} ({self.created_at:%Y-%m-%d %H:%M})"
