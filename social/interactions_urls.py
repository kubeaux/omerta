from django.urls import path

from . import interactions

app_name = "interactions"

urlpatterns = [
    path("<int:pk>/", interactions.entry_detail, name="entry_detail"),
    path("<int:pk>/like/", interactions.entry_like_toggle, name="entry_like_toggle"),
    path("<int:pk>/commenter/", interactions.entry_comment_create, name="entry_comment_create"),
]
