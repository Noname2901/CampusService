"""«Мансап» (CR-04, MVP): практика мен вакансия карточкалары.

Карточканы тек әкімші қолмен жасайды және өзгертеді (careers.services арқылы). Студент тек
жарияланған және мерзімі өтпеген карточкаларды көреді. Өтініш жұмыс берушінің сайтында,
бастапқы сілтеме арқылы беріледі: CampusService өтініш қабылдамайды және сыртқы жүйемен байланыспайды.
"""
from django.conf import settings
from django.db import models
from django.utils.translation import get_language, gettext_lazy as _

TITLE_MAX = 150
COMPANY_MAX = 150
LOCATION_MAX = 120
SUMMARY_MAX = 600
URL_MAX = 500
CAREER_LANGUAGES = ("kk", "ru", "en")
# Аударылатын өрістер. Компания атауы, мерзім және сілтеме түпнұсқа күйінде қалады.
TRANSLATED_FIELDS = ("title", "summary", "location")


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
    # Түпнұсқа тілі және дайын аудармалар {"ru": {"title": …, "summary": …, "location": …}, …}.
    # Аударма тек жариялау не өңдеу кезінде жасалады (careers.translation), бетті ашқанда емес.
    source_language = models.CharField(max_length=2, default="kk")
    translations = models.JSONField(default=dict, blank=True, editable=False)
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

    def _shown_language(self):
        language = (get_language() or "").split("-", 1)[0]
        if language != self.source_language and all(self.translations.get(language, {}).get(f) for f in TRANSLATED_FIELDS):
            return language
        return self.source_language

    def _localized(self, field):
        language = self._shown_language()
        if language != self.source_language:
            return self.translations[language][field]
        return getattr(self, field)

    @property
    def text_language(self):
        """Карточка мәтіні қай тілде көрсетіледі (аударма жоқ болса — түпнұсқа тілі)."""
        return self._shown_language()

    @property
    def localized_title(self):
        return self._localized("title")

    @property
    def localized_summary(self):
        return self._localized("summary")

    @property
    def localized_location(self):
        return self._localized("location")

    @property
    def missing_translations(self):
        return [lang for lang in CAREER_LANGUAGES if lang != self.source_language and lang not in self.translations]

    @property
    def is_published(self):
        return self.status == OfferStatus.PUBLISHED
