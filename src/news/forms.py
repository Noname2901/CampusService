from django import forms
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.forms import REQUIRED

from .models import BODY_MAX, LOCATION_MAX, NEWS_LANGUAGES, TITLE_MAX, NewsKind

TOO_LONG = _("The text is too long.")


class NewsForm(forms.Form):
    """Хабарландыру: тақырып, мәтін. Іс-шара: тақырып, сипаттама, басталу күні мен уақыты, орны.

    Уақыт жоба белдеуінде енгізіледі (TIME_ZONE, Asia/Almaty).
    """

    source_language = forms.ChoiceField(
        label=_("Original language"),
        choices=[(code, label) for code, label in settings.LANGUAGES if code in NEWS_LANGUAGES],
        required=False,
        initial="kk",
    )
    title = forms.CharField(
        label=_("Title"), max_length=TITLE_MAX,
        error_messages={"required": REQUIRED, "max_length": TOO_LONG},
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    body = forms.CharField(
        label=_("Text"), max_length=BODY_MAX,
        error_messages={"required": REQUIRED, "max_length": TOO_LONG},
        widget=forms.Textarea(attrs={"rows": 6}),
    )
    starts_at = forms.DateTimeField(
        label=_("Start date and time"), required=False,
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        help_text=_("Time zone: Asia/Almaty (UTC+5)."),
        error_messages={"invalid": _("Enter a valid date and time.")},
    )
    location = forms.CharField(
        label=_("Location"), max_length=LOCATION_MAX, required=False,
        error_messages={"max_length": TOO_LONG},
        widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": _("For example: Main building, assembly hall")}),
    )

    def __init__(self, *args, kind, original_start=None, **kwargs):
        self.kind = kind
        self.original_start = original_start
        super().__init__(*args, **kwargs)
        if kind == NewsKind.EVENT:
            self.fields["body"].label = _("Description")
            self.fields["starts_at"].required = True
            self.fields["starts_at"].error_messages["required"] = REQUIRED
            self.fields["location"].required = True
            self.fields["location"].error_messages["required"] = REQUIRED
        else:
            del self.fields["starts_at"]
            del self.fields["location"]

    def clean(self):
        cleaned = super().clean()
        starts_at = cleaned.get("starts_at")
        # Жаңа не өзгертілген басталу уақыты өткен шақта болмауы керек (бұрынғы мән өзгермесе — рұқсат).
        if self.kind == NewsKind.EVENT and starts_at and starts_at != self.original_start and starts_at < timezone.now():
            self.add_error("starts_at", _("The event cannot start in the past."))
        return cleaned
