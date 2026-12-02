from django.urls import path

from . import views

urlpatterns = [
    path("", views.deadline_list, name="deadline_list"),
    path("new/", views.deadline_create, name="deadline_create"),
    path("<int:pk>/edit/", views.deadline_edit, name="deadline_edit"),
    path("<int:pk>/delete/", views.deadline_delete, name="deadline_delete"),
]
