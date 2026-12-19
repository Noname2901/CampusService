"""Техникалық өтінімдер: өтінім, мәртебе тарихы, түсініктемелер, хабарламалар (CS-04–CS-14)."""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from campus.models import IssueCategory, Room, Workstation


class Status(models.TextChoices):
    """Мәртебелер реті: docs/requirements/workflow.md."""

    NEW = "new", _("New")
    ASSIGNED = "assigned", _("Assigned")
    IN_PROGRESS = "in_progress", _("In progress")
    SOLVED = "solved", _("Solved")
    CLOSED = "closed", _("Closed")


DESCRIPTION_MAX = 2000
COMMENT_MAX = 2000


class Ticket(models.Model):
    # Нөмір жазба сақталғаннан кейін бірден беріледі (бірегей id негізінде).
    number = models.CharField(_("number"), max_length=20, unique=True, null=True, editable=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tickets", verbose_name=_("author")
    )
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="tickets", verbose_name=_("room"))
    workstation = models.ForeignKey(
        Workstation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="tickets",
        verbose_name=_("workstation"),
    )
    # QR арқылы берілген өтінімдегі нақты жабдық. Ескі және қолмен берілген өтінімдерде бос.
    equipment = models.ForeignKey(
        "campus.Equipment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="tickets",
        verbose_name=_("equipment"),
    )
    category = models.ForeignKey(
        IssueCategory, on_delete=models.PROTECT, related_name="tickets", verbose_name=_("category")
    )
    description = models.TextField(_("description"), max_length=DESCRIPTION_MAX)
    status = models.CharField(_("status"), max_length=20, choices=Status.choices, default=Status.NEW)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assigned_tickets",
        verbose_name=_("assignee"),
    )
    resolution = models.TextField(_("solution"), blank=True, max_length=DESCRIPTION_MAX)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    # Маман бірінші рет тағайындалған уақыт: CS-14 есебіндегі created_at → assigned_at.
    assigned_at = models.DateTimeField(_("assigned"), null=True, blank=True)
    started_at = models.DateTimeField(_("work started"), null=True, blank=True)
    solved_at = models.DateTimeField(_("solved"), null=True, blank=True)
    closed_at = models.DateTimeField(_("closed"), null=True, blank=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("request")
        verbose_name_plural = _("requests")
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["assignee", "status"]),
        ]

    def __str__(self):
        return self.number

    @staticmethod
    def make_number(pk, created_at):
        return f"NUR-{created_at:%Y}-{pk:05d}"


class HistoryKind(models.TextChoices):
    CREATED = "created", _("Request created")
    ASSIGNED = "assigned", _("Specialist assigned")
    STATUS = "status", _("Status changed")
    REOPENED = "reopened", _("Returned to work")


class TicketHistory(models.Model):
    """Өзгерістер журналы (CS-10, NFR-07). Тек қосылады, өзгертілмейді және жойылмайды."""

    ticket = models.ForeignKey(Ticket, on_delete=models.PROTECT, related_name="history")
    kind = models.CharField(max_length=20, choices=HistoryKind.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    old_status = models.CharField(max_length=20, choices=Status.choices, blank=True)
    new_status = models.CharField(max_length=20, choices=Status.choices)
    old_assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    new_assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    note = models.TextField(blank=True, max_length=DESCRIPTION_MAX)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = _("history entry")
        verbose_name_plural = _("history")

    def __str__(self):
        return f"{self.ticket.number}: {self.old_status or '—'} → {self.new_status}"


class Comment(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.PROTECT, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    text = models.TextField(max_length=COMMENT_MAX)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = _("comment")
        verbose_name_plural = _("comments")


class NotificationKind(models.TextChoices):
    CREATED = "created", _("Request registered")
    STATUS = "status", _("Status changed")
    ASSIGNED_TO_YOU = "assigned_to_you", _("Assigned to you")
    REOPENED = "reopened", _("Returned to work")
    COMMENT = "comment", _("New comment")


class Notification(models.Model):
    """Жүйе ішіндегі хабарлама (CS-12, NFR-15).

    Мәтін сақталмайды: ол көрсетілген кезде пайдаланушы тілінде құрастырылады.
    Бір алушы мен бір event_id үшін тек бір хабарлама болады.
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    ticket = models.ForeignKey(Ticket, on_delete=models.PROTECT, related_name="notifications")
    kind = models.CharField(max_length=20, choices=NotificationKind.choices)
    status = models.CharField(max_length=20, choices=Status.choices)
    event_id = models.CharField(max_length=80)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("notification")
        verbose_name_plural = _("notifications")
        constraints = [
            models.UniqueConstraint(fields=["recipient", "event_id"], name="unique_notification_per_event"),
        ]


def _photo_storage():
    from .photos import photo_storage

    return photo_storage()


def _photo_upload_to(instance, filename):
    from .photos import photo_upload_to

    return photo_upload_to(instance, filename)


class TicketPhoto(models.Model):
    """CS-15: өтінімнің бір фотосуреті. Файл жабық қоймада, тікелей сілтемесі жоқ."""

    ticket = models.OneToOneField(Ticket, on_delete=models.CASCADE, related_name="photo")
    image = models.FileField(_("photo"), upload_to=_photo_upload_to, storage=_photo_storage, max_length=200)
    content_type = models.CharField(max_length=20)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    uploaded_at = models.DateTimeField()

    class Meta:
        verbose_name = _("request photo")
        verbose_name_plural = _("request photos")

    def __str__(self):
        return f"{self.ticket.number}: {self.image.name}"
