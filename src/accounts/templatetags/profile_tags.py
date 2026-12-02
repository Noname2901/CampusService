"""Профильді көрсету: никнейм не аты-жөні, аватар не инициалдар. Email ешқашан көрсетілмейді."""
from django import template
from django.urls import reverse
from django.utils.translation import gettext as _

register = template.Library()


def _profile(user):
    try:
        return user.profile
    except Exception:  # noqa: BLE001 — профилі жоқ ескі аккаунт
        return None


def public_name(user):
    profile = _profile(user)
    if profile is not None and profile.nickname:
        return profile.nickname
    name = user.get_full_name().strip()
    return name or _("Student #%(id)s") % {"id": user.pk}


def user_initials(user):
    letters = (user.first_name[:1] + user.last_name[:1]).upper()
    if letters:
        return letters
    profile = _profile(user)
    if profile is not None and profile.nickname:
        return profile.nickname[:1].upper()
    return "?"


@register.filter
def display_name(user):
    return public_name(user)


@register.filter
def initials(user):
    return user_initials(user)


@register.inclusion_tag("includes/avatar.html")
def avatar(user, size="", extra_class=""):
    """Аватар (тек кірген пайдаланушыларға берілетін сурет) не инициалдар."""
    profile = _profile(user)
    url = ""
    if profile is not None and profile.avatar:
        # Файл атауы әр жүктеуде жаңа (uuid): ?v= кэшті дұрыс жаңартады.
        url = reverse("avatar", args=[user.pk]) + "?v=" + profile.avatar.name.rsplit("/", 1)[-1].split(".")[0][:12]
    pixels = {"sm": 24, "lg": 64, "xl": 96}.get(size, 34)
    return {"url": url, "initials": user_initials(user), "size": size, "pixels": pixels, "extra_class": extra_class}
