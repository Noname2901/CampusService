"""«Кітапхана» (CR-05, MVP): кітаптар мен оқу ресурстарының каталогы.

Жазбаны тек әкімші library.services арқылы жасайды және өзгертеді. Студент пен оқытушы тек
жарияланған жазбаларды көреді. MVP шекарасы — каталог, іздеу және дереккөзге өту: брондау,
беру, қайтару және PDF жүктеу жоқ.
"""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

TITLE_MAX = 200
AUTHOR_MAX = 200
SUMMARY_MAX = 800
LOCATION_MAX = 120
URL_MAX = 500


class ItemKind(models.TextChoices):
    BOOK = "book", _("Book")
    RESOURCE = "resource", _("Learning resource")


class Topic(models.TextChoices):
    PROGRAMMING = "programming", _("Programming")
    DATABASES = "databases", _("Databases")
    NETWORKS = "networks", _("Networks")
    ANALYTICS = "analytics", _("Data analytics")
    AI = "ai", _("Artificial intelligence")
    IT_PROJECTS = "it_projects", _("IT projects")


# Материалдың өз тілі (интерфейс тілі емес). Атаулары settings.LANGUAGES-тен — әр тіл өз атауымен.
MATERIAL_LANGUAGES = [(code, name) for code, name in settings.LANGUAGES]


class ItemSource(models.TextChoices):
    MANUAL = "manual", _("Added manually")
    IMPORT = "import", _("Imported from CSV")


class ItemStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    PUBLISHED = "published", _("Published")
    UNPUBLISHED = "unpublished", _("Unpublished")


class LibraryItem(models.Model):
    kind = models.CharField(_("type"), max_length=20, choices=ItemKind.choices, default=ItemKind.BOOK)
    title = models.CharField(_("title"), max_length=TITLE_MAX)
    author = models.CharField(_("author"), max_length=AUTHOR_MAX)
    summary = models.TextField(_("short description"), max_length=SUMMARY_MAX, blank=True)
    # Сөреде не оқу залында орналасуы, мысалы «2-корпус, оқу залы, 14-сөре». Бос болуы мүмкін.
    location = models.CharField(_("shelf or reading room"), max_length=LOCATION_MAX, blank=True)
    # Тек https:// (library.services.validate_read_url). Бос болуы мүмкін.
    read_url = models.URLField(_("link for reading"), max_length=URL_MAX, blank=True)
    topic = models.CharField(_("topic"), max_length=20, choices=Topic.choices, blank=True)
    language = models.CharField(_("language of the material"), max_length=2, choices=MATERIAL_LANGUAGES, blank=True)
    # Импорт командасы (import_library) қойған жазба «import»; әкімші формасынан — «manual».
    # Қайта импорт бар жазбаларды ешқашан өзгертпейді — қолмен енгізілгені сақталады.
    source = models.CharField(max_length=10, choices=ItemSource.choices, default=ItemSource.MANUAL, editable=False)
    status = models.CharField(_("status"), max_length=12, choices=ItemStatus.choices, default=ItemStatus.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)

    class Meta:
        ordering = ["title", "id"]
        verbose_name = _("library item")
        verbose_name_plural = _("library items")
        indexes = [
            models.Index(fields=["status", "title"]),
            models.Index(fields=["status", "topic", "language"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.author}"

    @property
    def is_published(self):
        return self.status == ItemStatus.PUBLISHED


class SavedItem(models.Model):
    """Пайдаланушының «Сақталғандар» тізімі: аккаунтқа байланған, сондықтан кез келген құрылғыдан көрінеді."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_library_items")
    item = models.ForeignKey(LibraryItem, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["user", "item"], name="library_saved_unique_user_item")]

    def __str__(self):
        return f"{self.user_id} → {self.item_id}"
