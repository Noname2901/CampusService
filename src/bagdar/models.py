"""«Бағдар» сұрауларының есебі — тек жиілікті шектеу үшін (мәтін сақталмайды)."""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class AnswerSource(models.TextChoices):
    MODEL = "model", _("Model")
    BUILTIN = "builtin", _("Built-in hints")
    TICKET = "ticket", _("Request data")


class BagdarCall(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    source = models.CharField(max_length=10, choices=AnswerSource.choices)
    model_failed = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["user", "created_at"])]
        verbose_name = _("Bagdar request")
        verbose_name_plural = _("Bagdar requests")
