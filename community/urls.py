from django.urls import path

from . import views

app_name = "community"

urlpatterns = [
    path("annonces/", views.call_list, name="calls"),
    path("annonces/<int:pk>/", views.call_detail, name="call_detail"),
    path("annonces/<int:pk>/repondre/", views.call_reply, name="call_reply"),
    path("agenda/", views.event_list, name="events"),
    path("agenda/<int:pk>/rsvp/", views.event_rsvp, name="event_rsvp"),
    path("groupes/", views.group_list, name="groups"),
    path("scenes/", views.work_list, name="works"),
    path("scenes/<slug:slug>/", views.work_detail, name="work_detail"),
]
