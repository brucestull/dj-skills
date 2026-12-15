from rest_framework.routers import DefaultRouter

from .views import CognitiveDistortionViewSet, EmotionViewSet, SkillViewSet

app_name = "dj_skills"

router = DefaultRouter()
router.register("skills", SkillViewSet, basename="skill")
router.register("emotions", EmotionViewSet, basename="emotion")
router.register(
    "cognitive-distortions", CognitiveDistortionViewSet, basename="cognitive-distortion"
)

urlpatterns = router.urls
