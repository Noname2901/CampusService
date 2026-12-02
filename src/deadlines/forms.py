from datetime import timedelta

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.forms import REQUIRED

from .models import Deadline, Reminder

NO_REMINDER = ""


class DeadlineForm(forms.ModelForm):
    """Мерзім Asia/Almaty уақытымен енгізіледі (TIME_ZONE); datetime-local өрісі телефонда да ыңғайлы."""

    due_at = forms.DateTimeField(
        label=_("Due date and time"),
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        help_text=_("Time zone: Asia/Almaty (UTC+5)."),
        error_messages={"required": REQUIRED, "invalid": _("Enter a valid date and time.")},
    )
    remind_before = forms.TypedChoiceField(
        label=_("Email reminder"),
        choices=[(NO_REMINDER, _("No reminder"))] + list(Reminder.choices),
        coerce=int,
        empty_value=None,
        required=False,
    )

    class Meta:
        model = Deadline
        fields = ["title", "due_at", "remind_before"]
        labels = {"title": _("Title")}
        error_messages = {"title": {"required": REQUIRED, "max_length": _("The text is too long.")}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].widget.attrs.update({"autocomplete": "off", "maxlength": 200})
        if self.instance.pk and self.instance.remind_before is None:
            self.initial["remind_before"] = NO_REMINDER

    def clean(self):
        cleaned = super().clean()
        due_at, remind_before = cleaned.get("due_at"), cleaned.get("remind_before")
        if not due_at:
            return cleaned
        now = timezone.now()
        changed = not self.instance.pk or {"due_at", "remind_before"} & set(self.changed_data)
        if changed and due_at <= now:
            self.add_error("due_at", _("Choose a time in the future."))
        elif changed and remind_before is not None and due_at - timedelta(minutes=remind_before) <= now:
            self.add_error(
                "remind_before",
                _("The reminder time has already passed. Choose a shorter interval or no reminder."),
            )
        return cleaned
