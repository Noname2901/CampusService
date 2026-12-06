"""«Нұр» университетінің анықтамалықтары (CS-03)."""
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


class TranslatedNameMixin(models.Model):
    """Атауы kk/ru/en тілдерінде сақталады; ағымдағы тілге сай көрсетіледі."""

    name_kk = models.CharField(_("name (Kazakh)"), max_length=200)
    name_ru = models.CharField(_("name (Russian)"), max_length=200)
    name_en = models.CharField(_("name (English)"), max_length=200)

    class Meta:
        abstract = True

    @property
    def name(self):
        language = (get_language() or "kk")[:2]
        return getattr(self, f"name_{language}", "") or self.name_kk


class ActiveQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)


class Building(TranslatedNameMixin):
    code = models.CharField(_("code"), max_length=10, unique=True)
    address = models.CharField(_("address"), max_length=200)
    floors_count = models.PositiveSmallIntegerField(
        _("number of floors"), validators=[MinValueValidator(1), MaxValueValidator(30)]
    )
    is_active = models.BooleanField(_("active"), default=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        ordering = ["code"]
        verbose_name = _("building")
        verbose_name_plural = _("buildings")

    def __str__(self):
        return f"{self.code} — {self.name}"


class RoomType(models.TextChoices):
    LECTURE = "lecture", _("Lecture hall")
    SEMINAR = "seminar", _("Seminar room")
    COMPUTER_LAB = "computer_lab", _("Computer lab")
    LABORATORY = "laboratory", _("Laboratory")


class Room(models.Model):
    building = models.ForeignKey(
        Building, on_delete=models.PROTECT, related_name="rooms", verbose_name=_("building")
    )
    floor = models.PositiveSmallIntegerField(_("floor"), validators=[MinValueValidator(1)])
    number = models.CharField(_("number"), max_length=20)
    room_type = models.CharField(_("type"), max_length=20, choices=RoomType.choices)
    capacity = models.PositiveSmallIntegerField(_("seats"))
    is_active = models.BooleanField(_("active"), default=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        ordering = ["building__code", "floor", "number"]
        verbose_name = _("room")
        verbose_name_plural = _("rooms")
        constraints = [
            models.UniqueConstraint(fields=["building", "number"], name="unique_room_number_in_building"),
        ]

    def __str__(self):
        return self.code

    @property
    def code(self):
        return f"{self.building.code}-{self.number}"

    def clean(self):
        if self.building_id and self.floor and self.floor > self.building.floors_count:
            raise ValidationError(
                {"floor": _("The building has only %(count)s floors.") % {"count": self.building.floors_count}}
            )


class Workstation(models.Model):
    """Компьютерлік сыныптағы жеке жұмыс орны."""

    room = models.ForeignKey(
        Room, on_delete=models.PROTECT, related_name="workstations", verbose_name=_("room")
    )
    label = models.CharField(_("label"), max_length=20)
    is_active = models.BooleanField(_("active"), default=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        ordering = ["room", "label"]
        verbose_name = _("workstation")
        verbose_name_plural = _("workstations")
        constraints = [
            models.UniqueConstraint(fields=["room", "label"], name="unique_workstation_in_room"),
        ]

    def __str__(self):
        return f"{self.room.code} / {self.label}"


class EquipmentType(models.TextChoices):
    COMPUTER = "computer", _("Computer")
    MONITOR = "monitor", _("Monitor")
    PROJECTOR = "projector", _("Projector")
    SCREEN = "screen", _("Projection screen")
    INTERACTIVE_BOARD = "interactive_board", _("Interactive board")
    ACCESS_POINT = "access_point", _("Wi-Fi access point")
    SPEAKERS = "speakers", _("Speakers")
    MICROPHONE = "microphone", _("Microphone")
    PRINTER = "printer", _("Printer")
    LAB_DEVICE = "lab_device", _("Laboratory device")


class Equipment(models.Model):
    room = models.ForeignKey(
        Room, on_delete=models.PROTECT, related_name="equipment", verbose_name=_("room")
    )
    workstation = models.ForeignKey(
        Workstation,
        on_delete=models.PROTECT,
        related_name="equipment",
        null=True,
        blank=True,
        verbose_name=_("workstation"),
    )
    equipment_type = models.CharField(_("type"), max_length=30, choices=EquipmentType.choices)
    model_name = models.CharField(_("model"), max_length=120, blank=True)
    inventory_number = models.CharField(_("inventory number"), max_length=40, unique=True)
    is_active = models.BooleanField(_("active"), default=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        ordering = ["room", "workstation__label", "equipment_type", "inventory_number"]
        verbose_name = _("equipment")
        verbose_name_plural = _("equipment")

    def __str__(self):
        return f"{self.inventory_number} ({self.get_equipment_type_display()})"

    def clean(self):
        if self.workstation_id and self.room_id and self.workstation.room_id != self.room_id:
            raise ValidationError({"workstation": _("The workstation belongs to another room.")})


class IssueCategory(TranslatedNameMixin):
    """Ақау санаты. Тізім «Бағдар» бағалау жоспарымен бірдей (bagdar-lz12-plan.md, 3)."""

    code = models.SlugField(_("code"), max_length=30, unique=True)
    sort_order = models.PositiveSmallIntegerField(_("order"), default=0)
    is_active = models.BooleanField(_("active"), default=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        ordering = ["sort_order", "code"]
        verbose_name = _("issue category")
        verbose_name_plural = _("issue categories")

    def __str__(self):
        return self.name


class CalendarDayKind(models.TextChoices):
    DAY_OFF = "day_off", _("Day off (holiday or transferred day off)")
    WORKDAY = "workday", _("Working day (transferred working day)")


class WorkCalendarDay(models.Model):
    """Жұмыс күнтізбесінің ерекше күні (CS-16).

    Әдепкі кесте: дс–жм 09:00–18:00, түскі үзіліс 13:00–14:00, Asia/Almaty (Астана уақыты).
    Мұнда тек ерекшеліктер: мереке және ауыстырылған демалыс (day_off) не жұмыс күніне
    ауыстырылған сенбі/жексенбі (workday).
    """

    date = models.DateField(_("date"), unique=True)
    kind = models.CharField(_("type"), max_length=10, choices=CalendarDayKind.choices, default=CalendarDayKind.DAY_OFF)
    name = models.CharField(_("name"), max_length=200)
    source = models.CharField(_("source"), max_length=300, blank=True)

    class Meta:
        ordering = ["date"]
        verbose_name = _("work calendar exception")
        verbose_name_plural = _("work calendar exceptions")

    def __str__(self):
        return f"{self.date:%d.%m.%Y} — {self.name}"
