from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
import re

from .models import RegistrationApplication
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


def normalize_phone(value):
    digits = re.sub(r"\D", "", value or "")
    if not 8 <= len(digits) <= 15:
        return None
    return f"+{digits}"


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, trim_whitespace=True)
    last_name = serializers.CharField(max_length=150, trim_whitespace=True)
    phone = serializers.CharField(max_length=32, trim_whitespace=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False, style={"input_type": "password"})
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False, style={"input_type": "password"})

    def validate(self, attrs):
        attrs["first_name"] = attrs["first_name"].strip()
        attrs["last_name"] = attrs["last_name"].strip()
        normalized_phone = normalize_phone(attrs["phone"])
        if not attrs["first_name"] or not attrs["last_name"]:
            raise serializers.ValidationError("Введите имя и фамилию.")
        if not normalized_phone:
            raise serializers.ValidationError({"phone": "Введите корректный номер телефона с кодом страны."})
        if User.objects.filter(phone=normalized_phone).exists():
            raise serializers.ValidationError({"phone": "Заявка или аккаунт с этим номером уже существует."})
        attrs["phone"] = normalized_phone
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Пароли не совпадают."})
        candidate = User(first_name=attrs["first_name"], last_name=attrs["last_name"], phone=normalized_phone)
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        validated_data.pop("password_confirm")
        phone = validated_data.pop("phone")
        username = phone.removeprefix("+")
        user = User(
            username=username,
            phone=phone,
            role=User.Role.APPLICANT,
            **validated_data,
        )
        user.set_password(password)
        user.save()
        RegistrationApplication.objects.create(user=user)
        return user


class PhoneTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        normalized = normalize_phone(attrs.get(self.username_field, ""))
        if normalized:
            user = User.objects.filter(phone=normalized).only("username").first()
            if user:
                attrs[self.username_field] = user.username
        return super().validate(attrs)


class UserSerializer(serializers.ModelSerializer):
    athlete_id = serializers.IntegerField(source="athlete_profile.id", read_only=True, allow_null=True)
    registration_status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "username", "email", "phone", "first_name", "last_name", "role", "is_staff", "is_superuser", "athlete_id", "registration_status", "must_change_password")
        read_only_fields = ("id", "username", "email", "phone", "first_name", "last_name", "role", "is_staff", "is_superuser", "athlete_id", "registration_status")

    def get_registration_status(self, obj):
        try:
            return obj.registration_application.status
        except RegistrationApplication.DoesNotExist:
            return None


class RegistrationApplicationSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True, allow_null=True)
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = RegistrationApplication
        fields = ("id", "first_name", "last_name", "phone", "status", "created_at", "reviewed_at", "reviewed_by_name")
        read_only_fields = fields

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.get_full_name() or obj.reviewed_by.username if obj.reviewed_by else None


class RegisteredAthleteSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(read_only=True, allow_null=True)

    class Meta:
        model = User
        fields = ("id", "first_name", "last_name", "phone", "date_joined")
