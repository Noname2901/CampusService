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


def _password_messages(error):
    messages = []
    for item in error.error_list:
        message = PASSWORD_MESSAGES.get(item.code)
        if message is not None and message not in messages:
            messages.append(message)
    return messages or [_("This password is not allowed.")]


class PasswordResetRequestForm(forms.Form):
    """«Құпиясөзді ұмыттыңыз ба?»: тек email. Аккаунттың бар-жоғы ашылмайды."""

    email = forms.EmailField(
        label=_("Email"),
        max_length=254,
        error_messages={"required": REQUIRED, "invalid": _("Enter a valid email address.")},
        widget=forms.EmailInput(attrs={"autocomplete": "email", "inputmode": "email", "autofocus": True}),
    )


class NewPasswordForm(forms.Form):
    """Жаңа құпиясөз (сілтеме арқылы). PasswordResetConfirmView form_class(user, data) интерфейсі."""

    new_password1 = forms.CharField(
        label=_("New password"),
        strip=False,
        error_messages={"required": REQUIRED},
        help_text=_("At least 8 characters, not only digits."),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "autofocus": True}),
    )
    new_password2 = forms.CharField(
        label=_("Repeat the password"),
        strip=False,
        error_messages={"required": REQUIRED},
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("new_password1")
        password2 = cleaned.get("new_password2")
        if password1 and password2 and password1 != password2:
            self.add_error("new_password2", ValidationError(_("The passwords do not match.")))
            return cleaned
        if password1:
            try:
                password_validation.validate_password(password1, self.user)
            except ValidationError as error:
                self.add_error("new_password1", ValidationError(_password_messages(error)))
        return cleaned

    def save(self, commit=True):
        self.user.set_password(self.cleaned_data["new_password1"])
        if commit:
            self.user.save(update_fields=["password"])
        return self.user


class RoleForm(forms.Form):
    role = forms.ChoiceField(
        label=_("Role"), choices=Role.choices, error_messages={"required": REQUIRED}
    )


class StatusEmailsForm(forms.Form):
    """CS-18: мәртебе туралы email хабарламаларына келісім. Белгі қойылмаса — келісім жоқ."""

    status_emails = forms.BooleanField(
        label=_("Email me when the status of my request changes"), required=False,
    )


class ProfileForm(forms.Form):
    """Өз профилін өңдеу: аты, тегі, міндетті емес никнейм. Email және рөл мұнда өзгермейді."""

    first_name = forms.CharField(
        label=_("First name"), max_length=150, error_messages={"required": REQUIRED},
        widget=forms.TextInput(attrs={"autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        label=_("Last name"), max_length=150, error_messages={"required": REQUIRED},
        widget=forms.TextInput(attrs={"autocomplete": "family-name"}),
    )
    nickname = forms.CharField(
        label=_("Nickname (optional)"), required=False, max_length=64,
        help_text=_("3–32 characters: letters, digits, underscore. Shown in the community instead of your name."),
        widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false", "autocapitalize": "off", "placeholder": "nur_07…"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_first_name(self):
        return self.cleaned_data["first_name"].strip()

    def clean_last_name(self):
        return self.cleaned_data["last_name"].strip()

    def clean_nickname(self):
        from .models import Profile
        from .profile import nickname_error, nickname_key, normalize_nickname

        value = normalize_nickname(self.cleaned_data.get("nickname"))
        if not value:
            return ""
        error = nickname_error(value)
        if error:
            raise ValidationError(error)
        taken = Profile.objects.filter(nickname_key=nickname_key(value)).exclude(user=self.user).exists()
        if taken:
            raise ValidationError(NICKNAME_TAKEN)
        return value


NICKNAME_TAKEN = _("This nickname is already taken. Choose another one.")


class AvatarForm(forms.Form):
    avatar = forms.FileField(
        label=_("New avatar"),
        error_messages={"required": _("Choose an image file.")},
        help_text=_("JPEG, PNG or WebP, up to 5 MB, from 64 to 4096 px on each side. The image is cropped to a square."),
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )


class BlockAccountForm(forms.Form):
    reason = forms.CharField(
        label=_("Reason (optional)"), required=False, max_length=500,
        widget=forms.Textarea(attrs={"rows": 2, "autocomplete": "off"}),
    )


class CloseAccountForm(forms.Form):
    reason = forms.CharField(
        label=_("Reason for closing"), max_length=500,
        error_messages={"required": _("Write the reason for closing the account.")},
        widget=forms.Textarea(attrs={"rows": 3, "autocomplete": "off"}),
    )
    confirm = forms.BooleanField(
        label=_("I understand that closing cannot be undone: the person loses access, the email and the nickname are released."),
        error_messages={"required": _("Confirm that you want to close the account.")},
    )

    def clean_reason(self):
        reason = self.cleaned_data["reason"].strip()
        if not reason:
            raise ValidationError(_("Write the reason for closing the account."))
        return reason


class EmailCodeForm(forms.Form):
    """Email растау коды: 6 цифр. Бос орындар елеусіз қалады (мысалы, «123 456»)."""

    code = forms.CharField(
        label=_("Confirmation code"),
        max_length=12,
        error_messages={"required": _("Enter the code from the email.")},
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "pattern": "[0-9 ]*",
                "autofocus": True,
                "class": "code-input",
                "spellcheck": "false",
            }
        ),
    )

    def clean_code(self):
        code = "".join(self.cleaned_data["code"].split())
        if not (code.isdigit() and len(code) == 6):
            raise ValidationError(_("The code consists of 6 digits."))
        return code
