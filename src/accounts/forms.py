from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .models import Role

User = get_user_model()

REQUIRED = _("This field is required.")

# Django-ның құпиясөз тексерулері бар; хабарламалары өз аудармамызбен беріледі,
# себебі Django-ның қазақша аудармасы толық емес (NFR-10).
PASSWORD_MESSAGES = {
    "password_too_short": _("The password must contain at least 8 characters."),
    "password_too_common": _("This password is too common."),
    "password_entirely_numeric": _("The password cannot consist of digits only."),
    "password_too_similar": _("The password is too similar to your name or email."),
}


class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        label=_("Email"),
        max_length=150,
        error_messages={"required": REQUIRED, "invalid": _("Enter a valid email address.")},
        widget=forms.EmailInput(
            attrs={"autocomplete": "username", "autofocus": True, "inputmode": "email"}
        ),
    )
    password = forms.CharField(
        label=_("Password"),
        strip=False,
        error_messages={"required": REQUIRED},
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    error_messages = {
        # Есептік жазбаның бар-жоғын ашпайтын жалпы қате (CS-01).
        "invalid_login": _("Incorrect email or password."),
        "inactive": _("Incorrect email or password."),
    }

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class RegistrationForm(forms.Form):
    """Тіркелу формасы. Рөл өрісі жоқ: жаңа пайдаланушы әрқашан студент."""

    first_name = forms.CharField(
        label=_("First name"),
        max_length=150,
        error_messages={"required": REQUIRED},
        widget=forms.TextInput(attrs={"autocomplete": "given-name", "autofocus": True}),
    )
    last_name = forms.CharField(
        label=_("Last name"),
        max_length=150,
        error_messages={"required": REQUIRED},
        widget=forms.TextInput(attrs={"autocomplete": "family-name"}),
    )
    email = forms.EmailField(
        label=_("Email"),
        max_length=150,
        error_messages={"required": REQUIRED, "invalid": _("Enter a valid email address.")},
        widget=forms.EmailInput(attrs={"autocomplete": "email", "inputmode": "email"}),
    )
    password1 = forms.CharField(
        label=_("Password"),
        strip=False,
        error_messages={"required": REQUIRED},
        help_text=_("At least 8 characters, not only digits."),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label=_("Repeat the password"),
        strip=False,
        error_messages={"required": REQUIRED},
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(username__iexact=email).exists():
            raise ValidationError(_("An account with this email already exists."), code="exists")
        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", ValidationError(_("The passwords do not match.")))
            return cleaned
        if password1:
            candidate = User(
                username=cleaned.get("email") or "",
                email=cleaned.get("email") or "",
                first_name=cleaned.get("first_name") or "",
                last_name=cleaned.get("last_name") or "",
            )
            try:
                password_validation.validate_password(password1, candidate)
            except ValidationError as error:
                messages = []
                for item in error.error_list:
                    message = PASSWORD_MESSAGES.get(item.code)
                    if message is not None and message not in messages:
                        messages.append(message)
                self.add_error(
                    "password1",
                    ValidationError(messages or [_("This password is not allowed.")]),
                )
        return cleaned

    def save(self):
        data = self.cleaned_data
        return User.objects.create_user(
            username=data["email"],
            email=data["email"],
            password=data["password1"],
            first_name=data["first_name"].strip(),
            last_name=data["last_name"].strip(),
        )


class RoleForm(forms.Form):
    role = forms.ChoiceField(
        label=_("Role"), choices=Role.choices, error_messages={"required": REQUIRED}
    )
