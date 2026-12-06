"""«Мансап» (CR-04, MVP): практика мен вакансия карточкалары.

Карточканы тек әкімші қолмен жасайды және өзгертеді (careers.services арқылы). Студент тек
жарияланған және мерзімі өтпеген карточкаларды көреді. Өтініш жұмыс берушінің сайтында,
бастапқы сілтеме арқылы беріледі: CampusService өтініш қабылдамайды және сыртқы жүйемен байланыспайды.
"""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

TITLE_MAX = 150
COMPANY_MAX = 150
LOCATION_MAX = 120
SUMMARY_MAX = 600
URL_MAX = 500


class OfferKind(models.TextChoices):
    INTERNSHIP = "internship", _("Internship")
    VACANCY = "vacancy", _("Vacancy")


class OfferStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    PUBLISHED = "published", _("Published")
    UNPUBLISHED = "unpublished", _("Unpublished")


class CareerOffer(models.Model):
    kind = models.CharField(_("type"), max_length=20, choices=OfferKind.choices)
    title = models.CharField(_("title"), max_length=TITLE_MAX)
    company = models.CharField(_("company"), max_length=COMPANY_MAX)
    location = models.CharField(_("city or work format"), max_length=LOCATION_MAX)
    summary = models.TextField(_("short description"), max_length=SUMMARY_MAX)
    # Күн ғана: карточка осы күн Asia/Almaty бойынша аяқталғанша көрінеді. Бос — мерзімсіз.
    deadline = models.DateField(_("application deadline"), null=True, blank=True)
    source_url = models.URLField(_("source link"), max_length=URL_MAX)
    status = models.CharField(_("status"), max_length=12, choices=OfferStatus.choices, default=OfferStatus.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        verbose_name = _("career offer")
        verbose_name_plural = _("career offers")
        indexes = [models.Index(fields=["status", "kind", "deadline"])]

    def __str__(self):
        return f"{self.title} — {self.company}"

    @property
    def is_published(self):
        return self.status == OfferStatus.PUBLISHED
