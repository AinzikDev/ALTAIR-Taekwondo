from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView

from accounts.views import ChangePasswordView, LoginView, MeView, RegisterView, RegistrationApplicationViewSet
from club.views import (
    AchievementViewSet,
    AthleteViewSet,
    ClubSettingsView,
    CompetitionViewSet,
    ContactInquiryView,
    DashboardView,
    MediaItemViewSet,
    PricingViewSet,
    PublicStatsView,
    ScheduleViewSet,
    CoachViewSet,
    UploadedAssetView,
)

router = DefaultRouter()
router.register("coaches", CoachViewSet, basename="coach")
router.register("athletes", AthleteViewSet, basename="athlete")
router.register("competitions", CompetitionViewSet, basename="competition")
router.register("achievements", AchievementViewSet, basename="achievement")
router.register("media", MediaItemViewSet, basename="media")
router.register("schedule", ScheduleViewSet, basename="schedule")
router.register("pricing", PricingViewSet, basename="pricing")
router.register("registration-applications", RegistrationApplicationViewSet, basename="registration-application")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(router.urls)),
    path("api/v1/club/", ClubSettingsView.as_view(), name="club-settings"),
    path("api/v1/stats/", PublicStatsView.as_view(), name="public-stats"),
    path("api/v1/assets/<str:kind>/<int:pk>/<str:field>/", UploadedAssetView.as_view(), name="asset-file"),
    path("api/v1/contact/", ContactInquiryView.as_view(), name="contact"),
    path("api/v1/auth/register/", RegisterView.as_view(), name="register"),
    path("api/v1/auth/token/", LoginView.as_view(), name="token"),
    path("api/v1/auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("api/v1/auth/token/blacklist/", TokenBlacklistView.as_view(), name="token-blacklist"),
    path("api/v1/auth/me/", MeView.as_view(), name="me"),
    path("api/v1/auth/password/change/", ChangePasswordView.as_view(), name="change-password"),
    path("api/v1/dashboard/", DashboardView.as_view(), name="dashboard"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
