from functools import wraps

from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .services import get_role


def role_required(*roles):
    """Кірмеген пайдаланушы кіру бетіне жіберіледі, рөлі сәйкес келмесе — 403."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            from .verification import needs_verification

            if needs_verification(request.user):
                # Қорғаныстың екінші қабаты: email расталмаған жаңа аккаунттың сессиясы болмауы керек.
                logout(request)
                return redirect_to_login(request.get_full_path())
            if roles and get_role(request.user) not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
