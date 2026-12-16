from rest_framework.routers import DefaultRouter

from .views import SwitchViewSet

router = DefaultRouter()
router.register("switches", SwitchViewSet, basename="switch")
urlpatterns = router.urls
