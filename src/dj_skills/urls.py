from rest_framework.routers import DefaultRouter

from .views import SkillViewSet

app_name = "dj_skills"

router = DefaultRouter()
router.register("skills", SkillViewSet, basename="skill")

urlpatterns = router.urls
