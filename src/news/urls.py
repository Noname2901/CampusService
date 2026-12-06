from django.urls import path

from . import views

urlpatterns = [
    path("", views.feed, name="news_feed"),
    path("<int:pk>/", views.detail, name="news_detail"),
    path("manage/", views.manage_list, name="news_manage"),
    path("manage/new/<str:kind>/", views.create, name="news_create"),
    path("manage/<int:pk>/", views.edit, name="news_edit"),
    path("manage/<int:pk>/publish/", views.publish, name="news_publish"),
    path("manage/<int:pk>/unpublish/", views.unpublish, name="news_unpublish"),
]
