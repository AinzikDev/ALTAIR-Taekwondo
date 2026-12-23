from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Администратор"
        COACH = "coach", "Тренер"
        HEAD_COACH = "head_coach", "Главный тренер"
        ASSISTANT_COACH = "assistant_coach", "Помощник тренера"
        APPLICANT = "applicant", "Заявитель"
        ATHLETE = "athlete", "Спортсмен"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.ATHLETE)
    must_change_password = models.BooleanField(default=False)
    phone = models.CharField(max_length=16, unique=True, null=True, blank=True)
    # Retained for legacy accounts; authentication and registration no longer use Google OAuth.
    google_subject = models.CharField(max_length=255, unique=True, null=True, blank=True)

    @property
    def is_staff_role(self):
        return self.is_superuser or self.role in {
            self.Role.ADMIN,
            self.Role.COACH,
            self.Role.HEAD_COACH,
            self.Role.ASSISTANT_COACH,
        }


class RegistrationApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Новая"
        APPROVED = "APPROVED", "Одобрена"
        REJECTED = "REJECTED", "Отклонена"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="registration_application")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_registration_applications"
    )

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self):
        return f"{self.user.get_full_name()} — {self.status}"
