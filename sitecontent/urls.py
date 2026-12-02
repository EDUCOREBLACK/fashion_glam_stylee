from django.urls import path

from . import views

app_name = "sitecontent"

urlpatterns = [
    path("", views.story_list, name="story_list"),
    path("<slug:slug>/", views.story_detail, name="story_detail"),
]
