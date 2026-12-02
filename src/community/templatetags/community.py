from django import template
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def display_name(user):
    """Чатта тек аты мен тегі (NFR-09). Email ешқашан көрсетілмейді."""
    name = user.get_full_name().strip()
    return name or _("Student #%(id)s") % {"id": user.pk}


@register.filter
def initials(user):
    letters = (user.first_name[:1] + user.last_name[:1]).upper()
    return letters or "?"
