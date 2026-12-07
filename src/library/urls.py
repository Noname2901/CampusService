from django.urls import path

from . import views

urlpatterns = [
    path("", views.catalog, name="library_catalog"),
    path("saved/", views.saved, name="library_saved"),
    path("<int:pk>/save/", views.save, name="library_save"),
    path("<int:pk>/unsave/", views.unsave, name="library_unsave"),
    path("manage/", views.manage_list, name="library_manage"),
    path("manage/new/", views.create, name="library_create"),
    path("manage/<int:pk>/", views.edit, name="library_edit"),
    path("manage/<int:pk>/publish/", views.publish, name="library_publish"),
    path("manage/<int:pk>/unpublish/", views.unpublish, name="library_unpublish"),
]
