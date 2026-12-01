from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.db.models.signals import post_save
from django.dispatch import receiver

from . import throttle
from .models import Profile, Role


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, raw=False, **kwargs):
    """Жаңа пайдаланушы әрқашан «студент» рөлімен жасалады."""
    if created and not raw:
        Profile.objects.get_or_create(user=instance, defaults={"role": Role.STUDENT})


@receiver(user_login_failed)
def count_failed_login(sender, credentials, request=None, **kwargs):
    """Сайттағы және Django admin-дегі қате кіру әрекеттерін санайды."""
    if request is None:
        return
    throttle.register_failure(credentials.get("username"), throttle.client_ip(request))


@receiver(user_logged_in)
def reset_login_counters(sender, request, user, **kwargs):
    if request is None:
        return
    throttle.register_success(user.get_username(), throttle.client_ip(request))
