from django import forms
from django.utils.translation import gettext_lazy as _

from accounts.forms import REQUIRED

from . import services
from .models import AUTHOR_MAX, LOCATION_MAX, SUMMARY_MAX, TITLE_MAX, URL_MAX, ItemKind

TOO_LONG = _("The text is too long.")


class ItemForm(forms.Form):
    """Жазба: түрі, атауы, авторы; сипаттама, орналасуы және оқуға сілтеме — міндетті емес."""

    kind = forms.ChoiceField(label=_("Type"), choices=ItemKind.choices, error_messages={"required": REQUIRED})
    title = forms.CharField(label=_("Title"), max_length=TITLE_MAX,
                            error_messages={"required": REQUIRED, "max_length": TOO_LONG},
                            widget=forms.TextInput(attrs={"autocomplete": "off"}))
    author = forms.CharField(label=_("Author"), max_length=AUTHOR_MAX,
                             error_messages={"required": REQUIRED, "max_length": TOO_LONG},
                             widget=forms.TextInput(attrs={"autocomplete": "off"}))
    summary = forms.CharField(label=_("Short description"), max_length=SUMMARY_MAX, required=False,
                              error_messages={"max_length": TOO_LONG},
                              widget=forms.Textarea(attrs={"rows": 4}))
    location = forms.CharField(label=_("Shelf or reading room"), max_length=LOCATION_MAX, required=False,
                               error_messages={"max_length": TOO_LONG},
                               help_text=_("Optional. For example: Building 2, reading room, shelf 14"),
                               widget=forms.TextInput(attrs={"autocomplete": "off"}))
    read_url = forms.CharField(label=_("Link for reading"), max_length=URL_MAX, required=False,
                               error_messages={"max_length": TOO_LONG},
                               help_text=_("Optional. Only https:// links are accepted."),
                               widget=forms.URLInput(attrs={"autocomplete": "off", "placeholder": "https://"}))

    def clean_read_url(self):
        return services.validate_read_url(self.cleaned_data["read_url"].strip())
