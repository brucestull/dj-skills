from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("skills/", include("dj_skills.web_urls")),
    path("api/", include("dj_skills.urls")),
]
