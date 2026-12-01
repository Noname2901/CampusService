from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("cabinet/", views.dashboard, name="dashboard"),
    path("users/", views.user_list, name="user_list"),
    path("users/<int:user_id>/role/", views.change_role, name="change_role"),
]
