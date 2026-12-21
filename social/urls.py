from django.urls import path

from . import views

urlpatterns = [
    path("fil/", views.feed, name="feed"),
    path("membres/", views.members, name="members"),
    path("signaler/avis/<int:pk>/", views.report_entry, name="report_entry"),
    path("signaler/membre/<str:username>/", views.report_profile, name="report_profile"),
    path("u/<str:username>/suivre/", views.follow_toggle, name="follow_toggle"),
    path("u/<str:username>/abonnes/", views.follow_list, {"kind": "abonnes"}, name="followers"),
    path("u/<str:username>/abonnements/", views.follow_list, {"kind": "abonnements"}, name="following"),
]
