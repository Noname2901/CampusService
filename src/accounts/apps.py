from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = _("Accounts and roles")

    def ready(self):
        from django.db.models.signals import post_migrate

        from . import signals  # noqa: F401

        post_migrate.connect(_sync_admin_group, dispatch_uid="accounts.sync_admin_group")


def _sync_admin_group(sender, **kwargs):
    """Миграциядан кейін әкімші тобының құқықтарын жаңарту (мысалы, хат журналын қарау)."""
    from django.contrib.auth.models import Permission

    from .services import ensure_directory_admins_group

    try:
        ensure_directory_admins_group()
    except Permission.DoesNotExist:
        pass  # барлық қосымшаның құқықтары әлі жасалмаған; келесі сигналда қайталанады
