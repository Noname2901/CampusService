"""Қауымдастықтағы атау: никнейм, бос болса — аты мен тегі (NFR-09). Email ешқашан көрсетілмейді."""
from django import template

from accounts.templatetags.profile_tags import public_name, user_initials

register = template.Library()


@register.filter
def display_name(user):
    return public_name(user)


@register.filter
def initials(user):
    return user_initials(user)
