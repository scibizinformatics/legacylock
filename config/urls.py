from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.common.views import RootView

urlpatterns = [
    path("", RootView.as_view()),
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/", include("apps.common.urls")),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.switches.urls")),
    path("api/", include("apps.contracts.urls")),
    path("api/", include("apps.claims.urls")),
    path("api/", include("apps.transactions.urls")),
    path("api/", include("apps.notifications.urls")),
]
