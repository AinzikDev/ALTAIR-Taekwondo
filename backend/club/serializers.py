from django.urls import reverse
from django.db.models import Q
from rest_framework import serializers

from .models import (
    Achievement,
    AthleteProfile,
    ClubSettings,
    Coach,
    Competition,
    CompetitionResult,
    ContactInquiry,
    MediaItem,
    Pricing,
    TrainingSession,
)


class CoachSerializer(serializers.ModelSerializer):
    athlete_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Coach
        fields = (
            "id", "full_name", "position", "club_name", "federation", "bio", "education",
            "qualification", "dan", "birth_year", "experience_years", "achievements", "phone", "email",
            "photo", "interview_url", "profile_source_url", "athlete_count",
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.photo:
            data["photo"] = reverse("asset-file", kwargs={"kind": "coaches", "pk": instance.pk, "field": "photo"})
        return data


class AthleteSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="display_name", read_only=True)
    coach_name = serializers.CharField(source="coach.full_name", read_only=True, allow_null=True)
    achievements = serializers.SerializerMethodField()
    medals_count = serializers.SerializerMethodField()

    class Meta:
        model = AthleteProfile
        fields = (
            "id", "full_name", "coach", "coach_name", "bio", "belt", "dan", "weight_category",
            "age_category", "started_training", "profile_photo", "achievements", "medals_count",
        )
        read_only_fields = ("id", "coach", "coach_name", "age_category", "achievements")

    def get_achievements(self, obj):
        return list(obj.achievements.filter(is_published=True).values("id", "title", "description", "date"))

    def get_medals_count(self, obj):
        if "medals_count" in obj.__dict__:
            return obj.medals_count
        return obj.competition_results.filter(
            medal__in=CompetitionResult.Medal.values,
            competition__is_published=True,
        ).count()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.profile_photo:
            data["profile_photo"] = reverse("asset-file", kwargs={"kind": "athletes", "pk": instance.pk, "field": "profile_photo"})
        return data


class CompetitionResultSerializer(serializers.ModelSerializer):
    athlete_name = serializers.CharField(source="athlete.display_name", read_only=True)

    class Meta:
        model = CompetitionResult
        fields = ("id", "athlete", "athlete_name", "category", "place", "medal")


class CompetitionSerializer(serializers.ModelSerializer):
    results = serializers.SerializerMethodField()

    class Meta:
        model = Competition
        fields = ("id", "title", "date", "venue", "description", "photo", "results")

    def get_results(self, obj):
        results = obj.results.filter(athlete__is_public=True).filter(
            Q(athlete__age_category=AthleteProfile.Category.ADULT)
            | Q(athlete__guardian_publication_consent=True)
        ).select_related("athlete__user")
        return CompetitionResultSerializer(results, many=True).data

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.photo:
            data["photo"] = reverse("asset-file", kwargs={"kind": "competitions", "pk": instance.pk, "field": "photo"})
        return data


class AchievementSerializer(serializers.ModelSerializer):
    athlete_name = serializers.SerializerMethodField()
    athlete = serializers.SerializerMethodField()
    is_published = serializers.BooleanField(read_only=True)

    class Meta:
        model = Achievement
        fields = ("id", "title", "description", "date", "athlete", "athlete_name", "competition", "is_published")
        read_only_fields = ("athlete", "athlete_name", "is_published")

    def _athlete_is_public(self, athlete):
        return athlete and athlete.is_public and (
            athlete.age_category == AthleteProfile.Category.ADULT or athlete.guardian_publication_consent
        )

    def get_athlete(self, obj):
        return obj.athlete_id if self._athlete_is_public(obj.athlete) else None

    def get_athlete_name(self, obj):
        return obj.athlete.display_name if self._athlete_is_public(obj.athlete) else None


class MediaItemSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    status = serializers.CharField(read_only=True)
    athlete = serializers.PrimaryKeyRelatedField(
        queryset=AthleteProfile.objects.all(),
        required=False,
        allow_null=True,
        write_only=True,
    )

    class Meta:
        model = MediaItem
        fields = (
            "id", "title", "kind", "category", "file", "external_video_url", "description",
            "athlete", "author_name", "status", "submitted_at", "file_type", "file_size",
        )
        read_only_fields = ("id", "author_name", "status", "submitted_at")

    def get_author_name(self, obj):
        athlete = obj.athlete
        if athlete and (
            not athlete.is_public
            or (athlete.age_category != AthleteProfile.Category.ADULT and not athlete.guardian_publication_consent)
        ):
            return "ALTAIR"
        return obj.author.get_full_name() or obj.author.username

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.file or instance.cloudinary_public_id:
            data["file"] = reverse("asset-file", kwargs={"kind": "media", "pk": instance.pk, "field": "file"})
        return data


class TrainingSessionSerializer(serializers.ModelSerializer):
    weekday_label = serializers.CharField(source="get_weekday_display", read_only=True)
    coach_name = serializers.CharField(source="coach.full_name", read_only=True, allow_null=True)

    class Meta:
        model = TrainingSession
        fields = ("id", "weekday", "weekday_label", "starts_at", "ends_at", "age_group", "group_name", "coach", "coach_name", "venue")


class PricingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pricing
        fields = ("id", "title", "description", "amount", "currency")


class ClubSettingsSerializer(serializers.ModelSerializer):
    head_coach_name = serializers.CharField(source="head_coach.full_name", read_only=True, allow_null=True)

    class Meta:
        model = ClubSettings
        fields = ("name", "description", "head_coach", "head_coach_name", "address", "map_embed_url", "phone", "whatsapp_url", "telegram_url", "instagram_url", "opening_hours", "email")


class ContactInquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactInquiry
        fields = ("name", "email", "message")
