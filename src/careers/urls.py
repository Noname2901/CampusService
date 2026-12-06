from django.urls import path

from . import views

urlpatterns = [
    path("", views.offer_list, name="career_list"),
    path("manage/", views.manage_list, name="career_manage"),
    path("manage/new/", views.create, name="career_create"),
    path("manage/<int:pk>/", views.edit, name="career_edit"),
    path("manage/<int:pk>/publish/", views.publish, name="career_publish"),
    path("manage/<int:pk>/unpublish/", views.unpublish, name="career_unpublish"),
]
