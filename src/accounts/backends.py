from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from . import throttle


class ThrottledModelBackend(ModelBackend):
    """ModelBackend + кіру әрекеттерін шектеу.

    Бұғат кезінде тексеру құпиясөзге дейін тоқтайды (PermissionDenied), сондықтан
    шектеу сайттың кіру беті үшін де, Django admin кіруі үшін де бірдей әрекет етеді.
    Қателер мен сәтті кірулерді accounts.signals тіркейді.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if request is not None and throttle.lock_seconds(username, throttle.client_ip(request)):
            raise PermissionDenied
        return super().authenticate(request, username=username, password=password, **kwargs)
