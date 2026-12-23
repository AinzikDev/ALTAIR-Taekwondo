import logging
import mimetypes
from pathlib import Path

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Count, Q
from rest_framework import filters, generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import (
    IsClubManager,
    IsCoachOrManager,
    IsManagerOrReadOnly,
    IsOwnerOrClubManager,
    is_club_manager,
)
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
from .serializers import (
    AchievementSerializer,
    AthleteSerializer,
    ClubSettingsSerializer,
    CoachSerializer,
    CompetitionSerializer,
    ContactInquirySerializer,
    MediaItemSerializer,
    PricingSerializer,
    TrainingSessionSerializer,
)

logger = logging.getLogger("club.audit")


class CoachViewSet(viewsets.ModelViewSet):
    serializer_class = CoachSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["full_name", "qualification", "federation"]
    ordering_fields = ["full_name", "experience_years"]

    def get_queryset(self):
        user = self.request.user
        if is_club_manager(user):
            queryset = Coach.objects.all()
        elif user.is_authenticated and user.role == User.Role.ASSISTANT_COACH:
            queryset = Coach.objects.filter(Q(is_public=True) | Q(user=user))
        else:
            queryset = Coach.objects.filter(is_public=True)
        position = self.request.query_params.get("position")
        return queryset.filter(position=position) if position else queryset

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [IsCoachOrManager()]

    def perform_create(self, serializer):
        user = self.request.user
        if not (user.is_superuser or user.role in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH}):
            raise PermissionDenied("Создавать профили тренеров может главный тренер или администратор.")
        serializer.save(user=user)

    def perform_update(self, serializer):
        user = self.request.user
        if user.role == User.Role.ASSISTANT_COACH and serializer.instance.user_id != user.id:
            raise PermissionDenied("Помощник может редактировать только собственный профиль.")
        serializer.save()

    def perform_destroy(self, instance):
        user = self.request.user
        if not (user.is_superuser or user.role in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH}):
            raise PermissionDenied("Удалять профили тренеров может главный тренер или администратор.")
        instance.delete()


class AthleteViewSet(viewsets.ModelViewSet):
    serializer_class = AthleteSerializer
    permission_classes = [IsOwnerOrClubManager]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["user__first_name", "user__last_name", "user__username", "coach__full_name", "achievements__title"]
    ordering_fields = ["user__last_name", "started_training"]

    def get_queryset(self):
        user = self.request.user
        if is_club_manager(user):
            queryset = AthleteProfile.objects.select_related("user", "coach").all()
        elif user.is_authenticated and user.role == User.Role.ASSISTANT_COACH:
            queryset = AthleteProfile.objects.select_related("user", "coach").all()
            queryset = queryset.filter(coach__user=user)
        elif user.is_authenticated:
            queryset = AthleteProfile.objects.select_related("user", "coach").filter(user=user)
        else:
            queryset = AthleteProfile.objects.select_related("user", "coach").filter(is_public=True).filter(
                Q(age_category=AthleteProfile.Category.ADULT) | Q(guardian_publication_consent=True)
            )
        queryset = queryset.annotate(
            medals_count=Count(
                "competition_results",
                filter=Q(
                    competition_results__medal__in=CompetitionResult.Medal.values,
                    competition_results__competition__is_published=True,
                ),
                distinct=True,
            )
        )
        for field in ("belt", "age_category", "weight_category", "coach"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        return queryset.order_by("user__last_name", "user__first_name", "user__username").distinct()

    def perform_create(self, serializer):
        if self.request.user.role not in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH} and not self.request.user.is_superuser:
            raise PermissionDenied("Создавать карточки спортсменов могут только уполномоченные сотрудники.")
        serializer.save()

    def perform_update(self, serializer):
        user = self.request.user
        if user.role == User.Role.ASSISTANT_COACH:
            if serializer.instance.coach_id is None or serializer.instance.coach.user_id != user.id:
                raise PermissionDenied("Помощник может изменять только спортсменов своей группы.")
        if user.role == User.Role.ATHLETE and "profile_photo" in serializer.validated_data:
            serializer.save(is_public=False)
            logger.info(
                "Athlete profile photo submitted for review",
                extra={"actor_id": user.id, "athlete_id": serializer.instance.id},
            )
            return
        serializer.save()


class CompetitionViewSet(viewsets.ModelViewSet):
    serializer_class = CompetitionSerializer
    permission_classes = [IsManagerOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "venue", "description"]
    ordering_fields = ["date", "title"]

    def get_queryset(self):
        queryset = Competition.objects.prefetch_related("results__athlete__user")
        if not is_club_manager(self.request.user):
            queryset = queryset.filter(is_published=True)
        return queryset


class IsAchievementSubmitterOrManager(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        if request.method == "POST" and request.user.is_authenticated and request.user.role == User.Role.ATHLETE:
            return True
        return IsClubManager().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS or IsClubManager().has_permission(request, view):
            return True
        return bool(
            request.user.is_authenticated
            and request.user.role == User.Role.ATHLETE
            and obj.athlete_id
            and obj.athlete.user_id == request.user.id
            and not obj.is_published
        )


class AchievementViewSet(viewsets.ModelViewSet):
    serializer_class = AchievementSerializer
    permission_classes = [IsAchievementSubmitterOrManager]
    filter_backends = [filters.SearchFilter]
    search_fields = ["title", "description", "athlete__user__first_name", "athlete__user__last_name"]

    def get_queryset(self):
        queryset = Achievement.objects.select_related("athlete__user", "competition")
        user = self.request.user
        if is_club_manager(user):
            return queryset
        if user.is_authenticated and user.role == User.Role.ASSISTANT_COACH:
            queryset = queryset.filter(Q(is_published=True) | Q(athlete__coach__user=user))
        elif user.is_authenticated and user.role == User.Role.ATHLETE:
            if self.request.query_params.get("mine") == "true":
                return queryset.filter(athlete__user=user)
            queryset = queryset.filter(Q(is_published=True) | Q(athlete__user=user))
        else:
            queryset = queryset.filter(is_published=True)
        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == User.Role.ATHLETE:
            athlete = getattr(user, "athlete_profile", None)
            if athlete is None:
                raise NotFound("Профиль спортсмена не настроен.")
            serializer.save(athlete=athlete, is_published=False)
            return
        serializer.save()


class MediaItemViewSet(viewsets.ModelViewSet):
    serializer_class = MediaItemSerializer
    permission_classes = [IsManagerOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = [filters.SearchFilter]
    search_fields = ["title", "description", "author__first_name", "author__last_name"]

    def get_queryset(self):
        user = self.request.user
        queryset = MediaItem.objects.select_related("author", "athlete__user", "athlete__coach")
        public_items = Q(status=MediaItem.Status.APPROVED) & (
            Q(athlete__isnull=True)
            | Q(athlete__age_category=AthleteProfile.Category.ADULT)
            | Q(athlete__guardian_publication_consent=True)
        )
        queryset = queryset.all() if is_club_manager(user) else queryset.filter(public_items)
        kind = self.request.query_params.get("kind")
        category = self.request.query_params.get("category")
        if kind:
            queryset = queryset.filter(kind=kind)
        if category:
            queryset = queryset.filter(category=category)
        media_status = self.request.query_params.get("status")
        if media_status in MediaItem.Status.values:
            queryset = queryset.filter(status=media_status)
        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        requested_athlete = serializer.validated_data.get("athlete")
        if requested_athlete and not requested_athlete.can_publish_media:
            raise PermissionDenied("Для публикации материалов спортсмена младшей возрастной группы требуется согласие представителя.")
        uploaded_file = serializer.validated_data["file"]
        serializer.save(
            author=user,
            athlete=requested_athlete,
            file_type=mimetypes.guess_type(uploaded_file.name)[0] or "application/octet-stream",
            file_size=uploaded_file.size,
        )

    def perform_update(self, serializer):
        requested_athlete = serializer.validated_data.get("athlete")
        if requested_athlete and not requested_athlete.can_publish_media:
            raise PermissionDenied("Для публикации материалов спортсмена младшей возрастной группы требуется согласие представителя.")
        old_file = serializer.instance.file
        old_file_name = old_file.name if old_file else ""
        old_storage = old_file.storage if old_file else None
        updated = serializer.save()
        if old_file_name and updated.file and updated.file.name != old_file_name:
            old_storage.delete(old_file_name)

    def perform_destroy(self, instance):
        if instance.file:
            instance.file.delete(save=False)
        instance.delete()

    @action(detail=True, methods=["post"])
    def moderate(self, request, pk=None):
        media = self.get_object()
        user = request.user
        if not is_club_manager(user):
            raise PermissionDenied("Модерировать публикации может только тренер или администратор.")
        if media.status != MediaItem.Status.PENDING:
            raise PermissionDenied("Модерация доступна только для материалов, ожидающих проверки.")
        requested_status = request.data.get("status")
        if requested_status not in {MediaItem.Status.APPROVED, MediaItem.Status.REJECTED}:
            return Response({"status": ["Выберите approved или rejected."]}, status=status.HTTP_400_BAD_REQUEST)
        if requested_status == MediaItem.Status.APPROVED and media.athlete and not media.athlete.can_publish_media:
            raise PermissionDenied("Для публикации материала спортсмена требуется согласие законного представителя.")
        media.status = requested_status
        media.moderated_at = timezone.now()
        media.save(update_fields=["status", "moderated_at"])
        MediaModerationLog.objects.create(media=media, actor=user, decision=requested_status)
        logger.info(
            "Media moderation completed",
            extra={"actor_id": user.id, "media_id": media.id, "decision": requested_status},
        )
        return Response(MediaItemSerializer(media, context={"request": request}).data)

class ScheduleViewSet(viewsets.ModelViewSet):
    serializer_class = TrainingSessionSerializer
    permission_classes = [IsManagerOrReadOnly]
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["weekday", "starts_at"]

    def get_queryset(self):
        queryset = TrainingSession.objects.select_related("coach")
        user = self.request.user
        if not is_club_manager(user):
            queryset = queryset.filter(is_published=True)
            if user.is_authenticated and user.role == User.Role.ASSISTANT_COACH:
                queryset = TrainingSession.objects.select_related("coach").filter(
                    Q(is_published=True) | Q(coach__user=user)
                )
        coach_id = self.request.query_params.get("coach")
        if coach_id:
            queryset = queryset.filter(coach_id=coach_id)
        return queryset

    def perform_create(self, serializer):
        if self.request.user.role not in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH} and not self.request.user.is_superuser:
            raise PermissionDenied("Расписание может менять только администратор или главный тренер.")
        serializer.save()


class PricingViewSet(viewsets.ModelViewSet):
    serializer_class = PricingSerializer
    permission_classes = [IsManagerOrReadOnly]

    def get_queryset(self):
        queryset = Pricing.objects.all()
        if not is_club_manager(self.request.user):
            queryset = queryset.filter(is_published=True)
        return queryset


class ClubSettingsView(APIView):
    def get(self, request):
        settings_obj = ClubSettings.objects.select_related("head_coach").first()
        if settings_obj is None:
            return Response({})
        return Response(ClubSettingsSerializer(settings_obj).data)

    def patch(self, request):
        if not IsClubManager().has_permission(request, self):
            return Response({"detail": "Недостаточно прав."}, status=status.HTTP_403_FORBIDDEN)
        settings_obj = ClubSettings.objects.first()
        if settings_obj is None:
            settings_obj = ClubSettings()
        serializer = ClubSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UploadedAssetView(APIView):
    permission_classes = [permissions.AllowAny]
    assets = {
        "coaches": (Coach, "photo"),
        "athletes": (AthleteProfile, "profile_photo"),
        "competitions": (Competition, "photo"),
        "media": (MediaItem, "file"),
    }

    def get(self, request, kind, pk, field):
        asset_config = self.assets.get(kind)
        if asset_config is None or asset_config[1] != field:
            return Response({"detail": "Файл не найден."}, status=status.HTTP_404_NOT_FOUND)

        model, _ = asset_config
        obj = get_object_or_404(model, pk=pk)
        user = request.user
        authenticated = user.is_authenticated
        manager = authenticated and (
            user.is_superuser or user.role in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH}
        )
        assistant = authenticated and user.role == User.Role.ASSISTANT_COACH
        public = False

        if kind == "coaches":
            public = obj.is_public
            allowed = public or manager or (authenticated and obj.user_id == user.id)
        elif kind == "athletes":
            public = obj.is_public and (
                obj.age_category == AthleteProfile.Category.ADULT or obj.guardian_publication_consent
            )
            assigned_assistant = assistant and obj.coach_id and obj.coach.user_id == user.id
            allowed = public or manager or assigned_assistant or (authenticated and obj.user_id == user.id)
        elif kind == "competitions":
            public = obj.is_published
            allowed = public or manager
        else:
            athlete = obj.athlete
            public = obj.status == MediaItem.Status.APPROVED and (
                athlete is None
                or athlete.age_category == AthleteProfile.Category.ADULT
                or athlete.guardian_publication_consent
            )
            allowed = public or manager

        file = getattr(obj, field)
        if not allowed or not file:
            return Response({"detail": "Файл не найден."}, status=status.HTTP_404_NOT_FOUND)

        extension = Path(file.name).suffix.lower()
        content_type = getattr(obj, "file_type", "") if kind == "media" else ""
        content_type = content_type or mimetypes.types_map.get(extension, "application/octet-stream")
        try:
            storage = file.storage
            if (
                kind == "media"
                and request.query_params.get("variant") == "thumbnail"
                and getattr(storage, "is_cloudinary_private", False)
            ):
                file_handle = storage.open_variant(file.name, thumbnail=True)
            else:
                file_handle = file.open("rb")
        except OSError as exc:
            logger.exception("Protected asset retrieval failed", extra={"kind": kind, "asset_id": pk})
            raise APIException("Файл временно недоступен.") from exc
        response = FileResponse(file_handle, content_type=content_type, filename=Path(file.name).name)
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "public, max-age=300" if public else "private, no-store"
        return response


class ContactInquiryView(generics.CreateAPIView):
    serializer_class = ContactInquirySerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "contact"

    def perform_create(self, serializer):
        serializer.save()


class DashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        data = {"role": user.role}
        if hasattr(user, "athlete_profile"):
            data["profile_id"] = user.athlete_profile.id
            data["pending_media"] = user.media_submissions.filter(status=MediaItem.Status.PENDING).count()
        if is_club_manager(user):
            data["pending_media"] = MediaItem.objects.filter(status=MediaItem.Status.PENDING).count()
            data["athletes"] = AthleteProfile.objects.count()
            data["updated_at"] = timezone.now()
        elif user.role == User.Role.ASSISTANT_COACH:
            data["pending_media"] = MediaItem.objects.filter(
                status=MediaItem.Status.PENDING,
                athlete__coach__user=user,
            ).count()
            data["athletes"] = AthleteProfile.objects.filter(coach__user=user).count()
        return Response(data)


class PublicStatsView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        public_athletes = AthleteProfile.objects.filter(is_public=True).filter(
            Q(age_category=AthleteProfile.Category.ADULT) | Q(guardian_publication_consent=True)
        )
        public_results = CompetitionResult.objects.filter(
            competition__is_published=True,
            athlete__is_public=True,
            medal__in=CompetitionResult.Medal.values,
        ).filter(
            Q(athlete__age_category=AthleteProfile.Category.ADULT)
            | Q(athlete__guardian_publication_consent=True)
        )
        return Response(
            {
                "athletes": public_athletes.count(),
                "coaches": Coach.objects.filter(is_public=True).count(),
                "competitions": Competition.objects.filter(is_published=True).count(),
                "medals": public_results.count(),
            }
        )
