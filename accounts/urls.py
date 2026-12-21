from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("connexion/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="logout"),
    path("inscription/", views.signup, name="signup"),
    path("moi/", views.me, name="me"),
    path("moi/modifier/", views.profile_edit, name="profile_edit"),
    path("moi/donnees/", views.account_data, name="account_data"),
    path("moi/donnees/export.json", views.account_export, name="account_export"),
    path("moi/supprimer/", views.account_delete, name="account_delete"),
    path("u/<str:username>/", views.profile, name="profile"),
]
