from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class BagdarConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "bagdar"
    verbose_name = _("Bagdar assistant")
