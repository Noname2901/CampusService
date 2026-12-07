from django import forms
from django.conf import settings
from django.core.validators import URLValidator
from django.utils.translation import gettext_lazy as _

from accounts.forms import REQUIRED

from .models import CAREER_LANGUAGES, COMPANY_MAX, LOCATION_MAX, SUMMARY_MAX, TITLE_MAX, URL_MAX, OfferKind

TOO_LONG = _("The text is too long.")
BAD_URL = _("Enter a full link that starts with https:// or http://.")


class OfferForm(forms.Form):
    """Карточка: түрі, атауы, компания, қала не жұмыс форматы, қысқаша сипаттама, мерзім (міндетті емес), сілтеме."""

    source_language = forms.ChoiceField(
        label=_("Original language"),
        choices=[(code, label) for code, label in settings.LANGUAGES if code in CAREER_LANGUAGES],
        required=False, initial="kk",
        help_text=_("The position, description and city or format are translated into the other two languages "
                    "when the card is published. The company name, deadline and link stay as entered."),
    )
    kind = forms.ChoiceField(label=_("Type"), choices=OfferKind.choices, error_messages={"required": REQUIRED})
    title = forms.CharField(label=_("Position"), max_length=TITLE_MAX,
                            error_messages={"required": REQUIRED, "max_length": TOO_LONG},
                            widget=forms.TextInput(attrs={"autocomplete": "off"}))
    company = forms.CharField(label=_("Company"), max_length=COMPANY_MAX,
                              error_messages={"required": REQUIRED, "max_length": TOO_LONG},
                              widget=forms.TextInput(attrs={"autocomplete": "off"}))
    location = forms.CharField(label=_("City or work format"), max_length=LOCATION_MAX,
                               error_messages={"required": REQUIRED, "max_length": TOO_LONG},
                               widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": _("For example: Astana, office or Remote")}))
    summary = forms.CharField(label=_("Short description"), max_length=SUMMARY_MAX,
                              error_messages={"required": REQUIRED, "max_length": TOO_LONG},
                              widget=forms.Textarea(attrs={"rows": 4}))
    deadline = forms.DateField(label=_("Application deadline"), required=False, input_formats=["%Y-%m-%d"],
                               widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                               help_text=_("Optional. The card is hidden after this day ends (Astana time)."),
                               error_messages={"invalid": _("Enter a valid date.")})
    source_url = forms.CharField(label=_("Source link"), max_length=URL_MAX,
                                 error_messages={"required": REQUIRED, "max_length": TOO_LONG},
                                 help_text=_("Students apply on the employer's site using this link."),
                                 widget=forms.URLInput(attrs={"autocomplete": "off", "placeholder": "https://"}))

    def clean_source_url(self):
        value = self.cleaned_data["source_url"].strip()
        try:
            URLValidator(schemes=["http", "https"])(value)
        except forms.ValidationError:
            raise forms.ValidationError(BAD_URL) from None
        return value
