"""Қауымдастық ережелері (5-кезең).

Мәтін өзгергенде RULES_VERSION бір санға арттырылады: сонда әр студент чатқа келесі кірген кезде
жаңа ережелерді қайта қабылдайды. Ескі қабылдаулар тарих ретінде сақталады.
"""
from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy as _

RULES_VERSION = 1

# Қысқа тармақтар. Мәтіндер тек Django i18n арқылы (kk/ru/en).
RULES = (
    (_("Be respectful"), _("Write politely to everyone. Criticise ideas, not people. No insults, threats or hate speech.")),
    (_("No spam"), _("Do not post advertising, repeated or meaningless messages, chain letters or links to suspicious sites.")),
    (_("No bullying"), _("Do not mock, humiliate or pressure other students, and do not encourage others to do so.")),
    (_("No personal data of others"), _("Do not publish other people's phone numbers, addresses, photos, documents or passwords without their consent.")),
    (_("Report a message"), _("If a message breaks these rules, use “Complain” under it. The administrator reviews reports and can hide the message.")),
)


def has_accepted(user, version=None):
    from .models import RulesAcceptance

    version = version or RULES_VERSION
    return bool(user and user.is_authenticated) and RulesAcceptance.objects.filter(user=user, version=version).exists()


def acceptance(user, version=None):
    from .models import RulesAcceptance

    version = version or RULES_VERSION
    return RulesAcceptance.objects.filter(user=user, version=version).first()


def accept(user, version=None):
    """Ағымдағы нұсқаны қабылдау. Қайталанса — бірінші қабылдау уақыты сақталады."""
    from .models import RulesAcceptance

    version = version or RULES_VERSION
    try:
        with transaction.atomic():
            record, _created = RulesAcceptance.objects.get_or_create(user=user, version=version)
    except IntegrityError:
        record = RulesAcceptance.objects.get(user=user, version=version)
    return record
