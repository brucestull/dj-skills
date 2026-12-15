from rest_framework.routers import DefaultRouter

from .views import EmotionViewSet, SkillViewSet

app_name = "dj_skills"

router = DefaultRouter()
router.register("skills", SkillViewSet, basename="skill")
router.register("emotions", EmotionViewSet, basename="emotion")

urlpatterns = router.urls
