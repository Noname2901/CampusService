from django.conf import settings
from django.utils import translation
from django.utils.cache import patch_vary_headers


class LanguageMiddleware:
    """Интерфейс тілін таңдайды.

    Django-ның стандартты LocaleMiddleware-і браузердің Accept-Language
    тақырыбына қарайды. Жоспар бойынша (product-plan.md, 5.1) алғаш кірген
    пайдаланушы интерфейсті қазақ тілінде көруі керек, сондықтан тіл тек
    пайдаланушы өзі таңдағанда (тіл cookie-і) ауысады.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.supported = {code for code, _ in settings.LANGUAGES}

    def __call__(self, request):
        language = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if language not in self.supported:
            language = settings.LANGUAGE_CODE

        translation.activate(language)
        request.LANGUAGE_CODE = language

        response = self.get_response(request)

        patch_vary_headers(response, ("Cookie",))
        response.headers.setdefault("Content-Language", language)
        return response
