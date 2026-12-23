from django.contrib import admin
from django.db.models import Q
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    Achievement,
    AthleteProfile,
    ClubSettings,
    Coach,
    Competition,
    CompetitionResult,
    ContactInquiry,
    MediaItem,
    MediaModerationLog,
    Pricing,
    TrainingSession,
)


@admin.register(Coach)
class CoachAdmin(admin.ModelAdmin):
    list_display = ("full_name", "position", "qualification", "photo_preview", "is_public")
    list_filter = ("position", "is_public")
    search_fields = ("full_name", "federation")

    @admin.display(description="Фотография")
    def photo_preview(self, obj):
        if not obj.photo:
            return "—"
        url = reverse("asset-file", kwargs={"kind": "coaches", "pk": obj.pk, "field": "photo"})
        return format_html('<a href="{}" target="_blank" rel="noreferrer">Просмотреть</a>', url)


@admin.register(AthleteProfile)
class AthleteAdmin(admin.ModelAdmin):
    list_display = ("display_name", "coach", "belt", "age_category", "photo_preview", "is_public")
    list_filter = ("belt", "age_category", "is_public")
    search_fields = ("user__first_name", "user__last_name", "user__username")

    @admin.display(description="Фотография")
    def photo_preview(self, obj):
        if not obj.profile_photo:
            return "—"
        url = reverse("asset-file", kwargs={"kind": "athletes", "pk": obj.pk, "field": "profile_photo"})
        return format_html('<a href="{}" target="_blank" rel="noreferrer">Просмотреть</a>', url)


class CompetitionResultInline(admin.TabularInline):
    model = CompetitionResult
    extra = 0


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ("title", "date", "venue", "photo_preview", "is_published")
    list_filter = ("is_published",)
    inlines = [CompetitionResultInline]

    @admin.display(description="Фотография")
    def photo_preview(self, obj):
        if not obj.photo:
            return "—"
        url = reverse("asset-file", kwargs={"kind": "competitions", "pk": obj.pk, "field": "photo"})
        return format_html('<a href="{}" target="_blank" rel="noreferrer">Просмотреть</a>', url)


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("title", "date", "athlete", "competition", "is_published")
    list_filter = ("is_published", "date")
    search_fields = ("title", "description", "athlete__user__first_name", "athlete__user__last_name")


@admin.register(MediaItem)
class MediaItemAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "category", "author", "status", "submitted_at", "preview_link")
    list_filter = ("kind", "category", "status")
    search_fields = ("title", "description", "author__username")
    readonly_fields = ("submitted_at", "moderated_at", "cloudinary_public_id", "cloudinary_url", "file_type", "file_size")
    actions = ("approve_media", "reject_media")

    @admin.display(description="Файл")
    def preview_link(self, obj):
        if not obj.file:
            return "—"
        url = reverse("asset-file", kwargs={"kind": "media", "pk": obj.pk, "field": "file"})
        return format_html('<a href="{}" target="_blank" rel="noreferrer">Просмотреть</a>', url)

    @admin.action(description="Одобрить выбранные публикации")
    def approve_media(self, request, queryset):
        from django.utils import timezone

        eligible = queryset.filter(
            Q(athlete__isnull=True)
            | Q(athlete__age_category=AthleteProfile.Category.ADULT)
            | Q(athlete__guardian_publication_consent=True)
        )
        skipped = queryset.count() - eligible.count()
        eligible.update(status=MediaItem.Status.APPROVED, moderated_at=timezone.now())
        MediaModerationLog.objects.bulk_create(
            [
                MediaModerationLog(media_id=media_id, actor=request.user, decision=MediaItem.Status.APPROVED)
                for media_id in eligible.values_list("id", flat=True)
            ]
        )
        if skipped:
            self.message_user(request, f"{skipped} материал(ов) не одобрено: отсутствует согласие на публикацию.")

    @admin.action(description="Отклонить выбранные публикации")
    def reject_media(self, request, queryset):
        from django.utils import timezone

        MediaModerationLog.objects.bulk_create(
            [
                MediaModerationLog(media_id=media_id, actor=request.user, decision=MediaItem.Status.REJECTED)
                for media_id in queryset.values_list("id", flat=True)
            ]
        )
        queryset.update(status=MediaItem.Status.REJECTED, moderated_at=timezone.now())


admin.site.register([ClubSettings, TrainingSession, Pricing, ContactInquiry])


@admin.register(MediaModerationLog)
class MediaModerationLogAdmin(admin.ModelAdmin):
    list_display = ("media", "actor", "decision", "created_at")
    list_filter = ("decision", "created_at")
    readonly_fields = ("media", "actor", "decision", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False
