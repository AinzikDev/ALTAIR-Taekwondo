from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.permissions import IsClubManager
from club.models import AthleteProfile
from .models import RegistrationApplication
from .serializers import (
    PhoneTokenObtainPairSerializer,
    RegisterSerializer,
    RegisteredAthleteSerializer,
    RegistrationApplicationSerializer,
    UserSerializer,
)
from .services import notify_trainer_of_application

User = get_user_model()


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = serializer.save()
                application_id = user.registration_application.id
                transaction.on_commit(lambda: self._notify(application_id))
        except IntegrityError:
            return Response(
                {"phone": ["Заявка или аккаунт с этим номером уже существует."]},
                status=status.HTTP_409_CONFLICT,
            )
        refresh = RefreshToken.for_user(user)
        data = UserSerializer(user).data
        data["access"] = str(refresh.access_token)
        data["refresh"] = str(refresh)
        return Response(data, status=status.HTTP_201_CREATED)

    @staticmethod
    def _notify(application_id):
        application = RegistrationApplication.objects.select_related("user").filter(pk=application_id).first()
        if application:
            notify_trainer_of_application(application)


class LoginView(TokenObtainPairView):
    serializer_class = PhoneTokenObtainPairSerializer
    throttle_scope = "login"


class RegistrationApplicationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RegistrationApplicationSerializer
    permission_classes = [permissions.IsAuthenticated, IsClubManager]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ("user__first_name", "user__last_name", "user__phone")
    ordering_fields = ("created_at", "status")
    ordering = ("-created_at", "-id")

    def get_queryset(self):
        queryset = RegistrationApplication.objects.select_related("user", "reviewed_by")
        status_filter = self.request.query_params.get("status")
        if status_filter in RegistrationApplication.Status.values:
            queryset = queryset.filter(status=status_filter)
        return queryset

    @action(detail=False, methods=["get"])
    def summary(self, request):
        counts = RegistrationApplication.objects.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(status=RegistrationApplication.Status.PENDING)),
            approved=Count("id", filter=Q(status=RegistrationApplication.Status.APPROVED)),
            rejected=Count("id", filter=Q(status=RegistrationApplication.Status.REJECTED)),
        )
        return Response(counts)

    @action(detail=False, methods=["get"])
    def athletes(self, request):
        queryset = User.objects.filter(role=User.Role.ATHLETE).order_by("last_name", "first_name", "id")
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(phone__icontains=search)
            )
        page = self.paginate_queryset(queryset)
        serializer = RegisteredAthleteSerializer(page if page is not None else queryset, many=True)
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        decision = request.data.get("status")
        if decision not in {RegistrationApplication.Status.APPROVED, RegistrationApplication.Status.REJECTED}:
            return Response({"detail": "Выберите APPROVED или REJECTED."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            application = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
            if application.status != RegistrationApplication.Status.PENDING:
                return Response({"detail": "Эта заявка уже рассмотрена."}, status=status.HTTP_409_CONFLICT)
            application.status = decision
            application.reviewed_at = timezone.now()
            application.reviewed_by = request.user
            application.save(update_fields=("status", "reviewed_at", "reviewed_by"))
            if decision == RegistrationApplication.Status.APPROVED:
                user = application.user
                user.role = User.Role.ATHLETE
                user.is_active = True
                user.save(update_fields=("role", "is_active"))
                AthleteProfile.objects.get_or_create(user=user)
        return Response(RegistrationApplicationSerializer(application).data)


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        current_password = request.data.get("current_password", "")
        new_password = request.data.get("new_password", "")
        password_confirm = request.data.get("password_confirm", "")
        if not request.user.check_password(current_password):
            return Response({"current_password": ["Текущий пароль указан неверно."]}, status=status.HTTP_400_BAD_REQUEST)
        if new_password != password_confirm:
            return Response({"password_confirm": ["Пароли не совпадают."]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_password(new_password, user=request.user)
        except DjangoValidationError as exc:
            return Response({"new_password": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        request.user.set_password(new_password)
        request.user.must_change_password = False
        request.user.save(update_fields=("password", "must_change_password"))
        return Response(UserSerializer(request.user).data)
