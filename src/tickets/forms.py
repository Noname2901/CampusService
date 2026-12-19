from django import forms
from django.utils.translation import gettext_lazy as _

from accounts.forms import REQUIRED
from campus import qr
from campus.models import Building, IssueCategory, Room, Workstation

from .models import COMMENT_MAX, DESCRIPTION_MAX, Status
from .services import active_specialists

TEXT_TOO_LONG = _("The text is too long.")


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class TicketForm(forms.Form):
    """Өтінім беру (CS-04): корпус → қабат → аудитория → жұмыс орны, санат, сипаттама.

    Корпус не қабат өзгергенде форма «refresh» белгісімен қайта жіберіледі:
    тізімдер жаңарады, енгізілген мәтін сақталады, өтінім жасалмайды.
    """

    building = forms.ChoiceField(label=_("Building"), error_messages={"required": REQUIRED})
    floor = forms.TypedChoiceField(label=_("Floor"), coerce=int, error_messages={"required": REQUIRED})
    room = forms.ModelChoiceField(
        label=_("Classroom"),
        queryset=Room.objects.none(),
        error_messages={"required": _("Choose a classroom."), "invalid_choice": _("Choose a classroom.")},
    )
    workstation = forms.ModelChoiceField(
        label=_("Workstation"),
        queryset=Workstation.objects.none(),
        required=False,
        empty_label=_("Not a specific workstation"),
        error_messages={"invalid_choice": _("Choose a workstation from the list.")},
    )
    category = forms.ModelChoiceField(
        label=_("Problem type"),
        queryset=IssueCategory.objects.active(),
        empty_label=_("Choose a problem type"),
        error_messages={"required": REQUIRED, "invalid_choice": REQUIRED},
    )
    description = forms.CharField(
        label=_("Description"),
        max_length=DESCRIPTION_MAX,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=_("What exactly does not work? Up to 2000 characters."),
        error_messages={"required": _("Describe the problem."), "max_length": TEXT_TOO_LONG},
    )
    # QR жапсырмасынан келген нақты жабдық; мәні серверде қайта тексеріледі.
    equipment = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        data = self.data if self.is_bound else self.initial
        buildings = list(Building.objects.active())
        self.fields["building"].choices = [("", _("Choose a building"))] + [
            (b.code, f"{b.code} — {b.name}") for b in buildings
        ]
        self.fields["category"].label_from_instance = lambda c: c.name

        building = next((b for b in buildings if b.code == data.get("building")), None)
        floors = []
        if building:
            floors = list(
                Room.objects.active().filter(building=building).order_by("floor").values_list("floor", flat=True).distinct()
            )
        self.fields["floor"].choices = [("", _("Choose a floor"))] + [
            (f, _("Floor %(number)s") % {"number": f}) for f in floors
        ]
        floor = _int(data.get("floor"))
        rooms = Room.objects.none()
        if building and floor in floors:
            rooms = Room.objects.active().filter(building=building, floor=floor).select_related("building")
        self.fields["room"].queryset = rooms
        self.fields["room"].empty_label = _("Choose a classroom")
        self.fields["room"].label_from_instance = lambda r: f"{r.code} · {r.get_room_type_display()}"

        room_id = _int(data.get("room"))
        workstations = Workstation.objects.none()
        if room_id and rooms.filter(pk=room_id).exists():
            workstations = Workstation.objects.active().filter(room_id=room_id)
        self.fields["workstation"].queryset = workstations
        self.fields["workstation"].label_from_instance = lambda w: w.label

        # Тізім өзгергенде JavaScript форманы «refresh» белгісімен қайта жібереді (static/js/app.js).
        self.fields["building"].widget.attrs.update({"data-autosubmit": "", "data-refresh": "", "data-resets": "floor room workstation"})
        self.fields["floor"].widget.attrs.update({"data-autosubmit": "", "data-refresh": "", "data-resets": "room workstation"})
        self.fields["room"].widget.attrs.update({"data-autosubmit": "", "data-refresh": "", "data-resets": "workstation"})
        if not building:
            self.fields["floor"].widget.attrs["disabled"] = True
        if not rooms:
            self.fields["room"].widget.attrs["disabled"] = True

        self.building, self.floors, self.floor_value = building, floors, floor
        self.has_workstations = workstations.exists()

        # Жабдық таңдалған орынға сәйкес келсе ғана көрсетіледі.
        item = qr.find_equipment(data.get("equipment"))
        matches = (
            item is not None
            and item.room_id == room_id
            and item.workstation_id == _int(data.get("workstation"))
        )
        self.device = item if matches else None
        if self.device:
            self.device.public_name = qr.display_name(self.device)

    def clean(self):
        cleaned = super().clean()
        room, workstation = cleaned.get("room"), cleaned.get("workstation")
        if room and workstation and workstation.room_id != room.pk:
            self.add_error("workstation", _("The workstation does not belong to the chosen classroom."))
        value = cleaned.get("equipment")
        cleaned["equipment"] = None
        if value and room:
            if self.device is None:
                self.add_error(
                    None,
                    _("The equipment does not match the chosen classroom or workstation. Scan the QR code again."),
                )
            else:
                cleaned["equipment"] = self.device
        return cleaned


class QueueFilterForm(forms.Form):
    """Кезек сүзгілері (CS-07). Қате мәндер елеусіз қалады, сервер қатесі болмайды."""

    UNASSIGNED = "none"

    q = forms.CharField(label=_("Request number"), required=False, max_length=20)
    status = forms.ChoiceField(label=_("Status"), required=False)
    building = forms.ChoiceField(label=_("Building"), required=False)
    room = forms.ChoiceField(label=_("Classroom"), required=False)
    assignee = forms.ChoiceField(label=_("Assignee"), required=False)
    category = forms.ChoiceField(label=_("Problem type"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        any_label = _("All")
        self.fields["status"].choices = [("", any_label)] + list(Status.choices)
        buildings = list(Building.objects.all())
        self.fields["building"].choices = [("", any_label)] + [(b.code, f"{b.code} — {b.name}") for b in buildings]
        rooms = Room.objects.select_related("building")
        code = self.data.get("building")
        if code:
            rooms = rooms.filter(building__code=code)
        self.fields["room"].choices = [("", any_label)] + [(str(r.pk), r.code) for r in rooms]
        self.fields["assignee"].choices = [("", any_label), (self.UNASSIGNED, _("Not assigned"))] + [
            (str(u.pk), u.get_full_name() or u.email) for u in active_specialists()
        ]
        self.fields["building"].widget.attrs.update({"data-autosubmit": "", "data-resets": "room"})
        self.fields["category"].choices = [("", any_label)] + [
            (c.code, c.name) for c in IssueCategory.objects.all()
        ]

    def filter(self, queryset):
        if not self.is_valid():
            # Жарамсыз мәндерді алып тастап, қалғандарымен сүземіз.
            data = {k: v for k, v in self.cleaned_data.items() if k not in self.errors}
        else:
            data = self.cleaned_data
        if data.get("q"):
            queryset = queryset.filter(number__icontains=data["q"].strip())
        if data.get("status"):
            queryset = queryset.filter(status=data["status"])
        if data.get("building"):
            queryset = queryset.filter(room__building__code=data["building"])
        if data.get("room"):
            queryset = queryset.filter(room_id=int(data["room"]))
        if data.get("assignee") == self.UNASSIGNED:
            queryset = queryset.filter(assignee__isnull=True)
        elif data.get("assignee"):
            queryset = queryset.filter(assignee_id=int(data["assignee"]))
        if data.get("category"):
            queryset = queryset.filter(category__code=data["category"])
        return queryset

    @property
    def is_filtered(self):
        return any(self.data.get(name) for name in self.fields)


class AssignForm(forms.Form):
    specialist = forms.ModelChoiceField(
        label=_("IT specialist"),
        queryset=active_specialists(),
        empty_label=_("Choose a specialist"),
        error_messages={"required": _("Choose an active IT specialist."), "invalid_choice": _("Choose an active IT specialist.")},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["specialist"].queryset = active_specialists()
        self.fields["specialist"].label_from_instance = lambda u: u.get_full_name() or u.email


class TextForm(forms.Form):
    text = forms.CharField(
        max_length=COMMENT_MAX,
        widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={"required": REQUIRED, "max_length": TEXT_TOO_LONG},
    )


class ReportForm(forms.Form):
    date_from = forms.DateField(
        label=_("From"),
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
        error_messages={"required": REQUIRED, "invalid": _("Enter a valid date.")},
    )
    date_to = forms.DateField(
        label=_("To"),
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
        error_messages={"required": REQUIRED, "invalid": _("Enter a valid date.")},
    )

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("date_from"), cleaned.get("date_to")
        if start and end and end < start:
            raise forms.ValidationError(_("The end date cannot be earlier than the start date."))
        return cleaned


class PhotoForm(forms.Form):
    """CS-15: бір фотосурет. Көлемі мен нақты форматы серверде тексеріледі (tickets.photos)."""

    photo = forms.FileField(
        label=_("Photo of the problem"),
        error_messages={"required": _("Choose a JPEG or PNG photo."), "empty": _("The file is empty.")},
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png"}),
    )
