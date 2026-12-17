"""HTML pages. Mount them apart from the API, for example:

path("skills/", include("dj_skills.web_urls")),
"""

from django.urls import path

from . import web_views as views

app_name = "skills"

urlpatterns = [
    path("", views.today, name="today"),
    path("check-in/", views.check_in, name="check-in"),
    path("check-in/quick/", views.quick_check_in, name="quick-check-in"),
    path("check-in/<int:pk>/", views.check_in, name="check-in-edit"),
    path("check-in/<int:pk>/delete/", views.delete_check_in, name="check-in-delete"),
    path("history/", views.history, name="history"),
    path("history/download/", views.download, name="download"),
    path("emotions/", views.emotion_list, name="emotions"),
    path("emotions/random/", views.random_emotion, name="random-emotion"),
    path("emotions/<int:pk>/", views.emotion_detail, name="emotion"),
    path("distortions/", views.distortion_list, name="distortions"),
    path("distortions/random/", views.random_distortion, name="random-distortion"),
    path("distortions/<int:pk>/", views.distortion_detail, name="distortion"),
    path("my-skills/", views.skill_list, name="my-skills"),
    path("my-skills/add/", views.skill_form, name="skill-add"),
    path("my-skills/<int:pk>/", views.skill_form, name="skill-edit"),
    path("my-skills/<int:pk>/delete/", views.delete_skill, name="skill-delete"),
]
