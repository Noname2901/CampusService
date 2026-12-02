from django import template
from django.utils import timezone
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def age(value):
    """Өтінімнің жасы қысқа түрде: «5 мин», «3 сағ», «2 күн» (кезек пен кабинет үшін)."""
    if not value:
        return ""
    minutes = max(0, int((timezone.now() - value).total_seconds() // 60))
    if minutes < 60:
        return _("%(n)s min") % {"n": minutes}
    hours = minutes // 60
    if hours < 48:
        return _("%(n)s h") % {"n": hours}
    return _("%(n)s d") % {"n": hours // 24}


@register.filter
def initials(user):
    if not user:
        return ""
    first = (user.first_name or user.email or "?")[:1]
    last = (user.last_name or "")[:1]
    return (first + last).upper()
