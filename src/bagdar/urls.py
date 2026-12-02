from django.urls import path

from . import views

urlpatterns = [
    path("ask/", views.ask, name="bagdar_ask"),
    path("dialog/", views.dialog, name="bagdar_dialog"),
    path("reset/", views.reset, name="bagdar_reset"),
]
