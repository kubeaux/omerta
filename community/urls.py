from django.urls import path

from . import views

app_name = "community"

urlpatterns = [
    path("annonces/", views.call_list, name="calls"),
    path("annonces/nouvelle/", views.call_create, name="call_create"),
    path("annonces/<int:pk>/", views.call_detail, name="call_detail"),
    path("annonces/<int:pk>/repondre/", views.call_reply, name="call_reply"),
    path("annonces/<int:pk>/statut/", views.call_toggle_open, name="call_toggle_open"),
    path("agenda/", views.event_list, name="events"),
    path("agenda/nouveau/", views.event_create, name="event_create"),
    path("agenda/<int:pk>/rsvp/", views.event_rsvp, name="event_rsvp"),
    path("groupes/", views.group_list, name="groups"),
    path("groupes/nouveau/", views.group_create, name="group_create"),
    path("groupes/<slug:slug>/", views.group_detail, name="group_detail"),
    path("groupes/<slug:slug>/rejoindre/", views.group_toggle, name="group_toggle"),
    path("scenes/", views.work_list, name="works"),
    path("scenes/nouvelle/", views.work_create, name="work_create"),
    path("scenes/<slug:slug>/", views.work_detail, name="work_detail"),
    path("scenes/<slug:slug>/credit/", views.work_add_credit, name="work_add_credit"),
    path("annuaire/", views.directory, name="directory"),
    path("profil-acteur/", views.actor_profile_edit, name="actor_profile_edit"),
    path("invitations/", views.invites_view, name="invites"),
    path("invitations/creer/", views.invite_create, name="invite_create"),
    path("signaler/<str:target_type>/<int:pk>/", views.report_target, name="report_target"),
]
