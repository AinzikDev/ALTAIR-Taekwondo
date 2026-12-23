import mimetypes
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models import Q
from django.db.models.fields.files import FieldFile
from PIL import Image, UnidentifiedImageError
from django.utils import timezone


IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]
VIDEO_EXTENSIONS = ["mp4", "mov", "webm"]


def validate_media_size(file):
    if file.size > 50 * 1024 * 1024:
        raise ValidationError("Файл не должен превышать 50 МБ.")


def validate_media_content(file):
    if isinstance(file, FieldFile) and file._committed:
        return
    extension = Path(file.name).suffix.lower().lstrip(".")
    opened_by_validator = isinstance(file, FieldFile) and file._file is None
    image_header_valid = False
    try:
        file.seek(0)
        header = file.read(12)
        if extension in IMAGE_EXTENSIONS:
            file.seek(0)
            with Image.open(file) as image:
                expected_format = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}[extension]
                if image.format != expected_format:
                    raise ValidationError("Формат изображения не соответствует расширению файла.")
                image.verify()
            image_header_valid = True
    except (UnidentifiedImageError, OSError, EOFError) as exc:
        raise ValidationError("Не удалось проверить содержимое изображения.") from exc
    finally:
        if opened_by_validator:
            file.close()
        else:
            file.seek(0)
    valid = (
        image_header_valid
        or (extension in {"mp4", "mov"} and header[4:8] == b"ftyp")
        or (extension == "webm" and header.startswith(b"\x1a\x45\xdf\xa3"))
    )
    if not valid:
        raise ValidationError("Содержимое файла не соответствует поддерживаемому формату.")


class Coach(models.Model):
    class Position(models.TextChoices):
        HEAD = "head", "Старший тренер"
        ASSISTANT = "assistant", "Помощник тренера"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="coach_profile")
    full_name = models.CharField(max_length=200)
    position = models.CharField(max_length=20, choices=Position.choices, default=Position.ASSISTANT)
    club_name = models.CharField(max_length=120, blank=True, default="ALTAIR")
    federation = models.CharField(max_length=200, blank=True)
    bio = models.TextField(blank=True)
    education = models.TextField(blank=True)
    qualification = models.CharField(max_length=200, blank=True)
    dan = models.CharField(max_length=80, blank=True)
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    experience_years = models.PositiveSmallIntegerField(null=True, blank=True)
    achievements = models.TextField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    photo = models.ImageField(upload_to="coaches/", blank=True, validators=[FileExtensionValidator(IMAGE_EXTENSIONS), validate_media_size, validate_media_content])
    interview_url = models.URLField(blank=True)
    profile_source_url = models.URLField(blank=True)
    is_public = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["position", "full_name"]

    def __str__(self):
        return self.full_name

    @property
    def athlete_count(self):
        return self.athletes.filter(is_public=True).filter(
            Q(age_category=AthleteProfile.Category.ADULT) | Q(guardian_publication_consent=True)
        ).count()


class AthleteProfile(models.Model):
    class Belt(models.TextChoices):
        WHITE = "white", "Белый"
        YELLOW = "yellow", "Жёлтый"
        GREEN = "green", "Зелёный"
        BLUE = "blue", "Синий"
        RED = "red", "Красный"
        BLACK = "black", "Чёрный"

    class Category(models.TextChoices):
        CHILD = "child", "Дети"
        JUNIOR = "junior", "Юниоры"
        ADULT = "adult", "Взрослые"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="athlete_profile")
    coach = models.ForeignKey(Coach, on_delete=models.SET_NULL, null=True, blank=True, related_name="athletes")
    bio = models.TextField(blank=True)
    belt = models.CharField(max_length=16, choices=Belt.choices, blank=True)
    dan = models.CharField(max_length=80, blank=True)
    weight_category = models.CharField(max_length=80, blank=True)
    age_category = models.CharField(max_length=16, choices=Category.choices, blank=True)
    started_training = models.DateField(null=True, blank=True)
    profile_photo = models.ImageField(upload_to="athletes/", blank=True, validators=[FileExtensionValidator(IMAGE_EXTENSIONS), validate_media_size, validate_media_content])
    guardian_publication_consent = models.BooleanField(default=False)
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["user__last_name", "user__first_name", "user__username"]

    @property
    def display_name(self):
        return f"{self.user.first_name} {self.user.last_name}".strip() or self.user.username

    @property
    def can_publish_media(self):
        return self.age_category == self.Category.ADULT or self.guardian_publication_consent

    def __str__(self):
        return self.display_name


class ClubSettings(models.Model):
    name = models.CharField(max_length=160, default="ALTAIR")
    description = models.TextField(blank=True)
    head_coach = models.ForeignKey(Coach, on_delete=models.SET_NULL, null=True, blank=True, related_name="clubs")
    address = models.CharField(max_length=250, blank=True)
    map_embed_url = models.URLField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    whatsapp_url = models.URLField(blank=True)
    telegram_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    opening_hours = models.TextField(blank=True)
    email = models.EmailField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Competition(models.Model):
    title = models.CharField(max_length=200)
    date = models.DateField()
    venue = models.CharField(max_length=250, blank=True)
    description = models.TextField(blank=True)
    photo = models.ImageField(upload_to="competitions/", blank=True, validators=[FileExtensionValidator(IMAGE_EXTENSIONS), validate_media_size, validate_media_content])
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return self.title


class CompetitionResult(models.Model):
    class Medal(models.TextChoices):
        GOLD = "gold", "Золото"
        SILVER = "silver", "Серебро"
        BRONZE = "bronze", "Бронза"

    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="results")
    athlete = models.ForeignKey(AthleteProfile, on_delete=models.CASCADE, related_name="competition_results")
    category = models.CharField(max_length=120, blank=True)
    place = models.PositiveSmallIntegerField(null=True, blank=True)
    medal = models.CharField(max_length=10, choices=Medal.choices, blank=True)

    class Meta:
        ordering = ["place", "athlete__user__last_name"]
        constraints = [
            models.UniqueConstraint(fields=["competition", "athlete", "category"], name="unique_athlete_competition_category")
        ]

    def __str__(self):
        return f"{self.athlete} — {self.competition}"


class Achievement(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    date = models.DateField(null=True, blank=True)
    athlete = models.ForeignKey(AthleteProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="achievements")
    competition = models.ForeignKey(Competition, on_delete=models.SET_NULL, null=True, blank=True, related_name="achievements")
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date", "title"]

    def __str__(self):
        return self.title


class MediaItem(models.Model):
    class Kind(models.TextChoices):
        PHOTO = "photo", "Фото"
        VIDEO = "video", "Видео"

    class Category(models.TextChoices):
        TRAINING = "training", "Тренировка"
        COMPETITION = "competition", "Соревнование"
        AWARD = "award", "Награждение"
        TEAM = "team", "Команда"
        ATHLETE = "athlete", "Спортсмены"
        EVENT = "event", "Мероприятие"

    class Status(models.TextChoices):
        PENDING = "pending", "На модерации"
        APPROVED = "approved", "Одобрено"
        REJECTED = "rejected", "Отклонено"

    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    category = models.CharField(max_length=20, choices=Category.choices)
    file = models.FileField(
        upload_to="gallery/",
        validators=[FileExtensionValidator(IMAGE_EXTENSIONS + VIDEO_EXTENSIONS), validate_media_size, validate_media_content],
    )
    external_video_url = models.URLField(blank=True)
    description = models.TextField(blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="media_submissions")
    athlete = models.ForeignKey(AthleteProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="media")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    submitted_at = models.DateTimeField(default=timezone.now)
    moderated_at = models.DateTimeField(null=True, blank=True)
    cloudinary_public_id = models.CharField(max_length=300, blank=True)
    cloudinary_url = models.URLField(max_length=1024, blank=True)
    file_type = models.CharField(max_length=120, blank=True)
    file_size = models.PositiveBigIntegerField(default=0)

    class Meta:
        ordering = ["-submitted_at"]

    def clean(self):
        if self.file and self.file.name:
            extension = Path(self.file.name).suffix.lower().lstrip(".")
            valid = IMAGE_EXTENSIONS if self.kind == self.Kind.PHOTO else VIDEO_EXTENSIONS
            if extension not in valid:
                raise ValidationError({"file": "Формат файла не соответствует выбранному типу медиа."})

    def save(self, *args, **kwargs):
        if self.file and not self.file._committed:
            self.file_size = self.file.size
            self.file_type = mimetypes.guess_type(self.file.name)[0] or "application/octet-stream"
        self.full_clean()
        super().save(*args, **kwargs)
        if self.file and getattr(self.file.storage, "is_cloudinary_private", False):
            self.cloudinary_public_id = self.file.name
            self.cloudinary_url = self.file.storage.private_url(self.file.name)
            models.Model.save(
                self,
                update_fields=["cloudinary_public_id", "cloudinary_url"],
            )

    def __str__(self):
        return self.title


class TrainingSession(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Понедельник"
        TUESDAY = 1, "Вторник"
        WEDNESDAY = 2, "Среда"
        THURSDAY = 3, "Четверг"
        FRIDAY = 4, "Пятница"
        SATURDAY = 5, "Суббота"
        SUNDAY = 6, "Воскресенье"

    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    starts_at = models.TimeField()
    ends_at = models.TimeField()
    age_group = models.CharField(max_length=100, blank=True)
    group_name = models.CharField(max_length=100, blank=True)
    coach = models.ForeignKey(Coach, on_delete=models.SET_NULL, null=True, blank=True, related_name="sessions")
    venue = models.CharField(max_length=250, blank=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["weekday", "starts_at"]

    def __str__(self):
        return f"{self.get_weekday_display()} {self.starts_at}"


class Pricing(models.Model):
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=8, default="KGS")
    is_published = models.BooleanField(default=True)

    def __str__(self):
        return self.title


class ContactInquiry(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    message = models.TextField(max_length=3000)
    created_at = models.DateTimeField(default=timezone.now)
    is_resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} — {self.created_at:%Y-%m-%d}"


class MediaModerationLog(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", "Одобрено"
        REJECTED = "rejected", "Отклонено"

    media = models.ForeignKey(MediaItem, on_delete=models.CASCADE, related_name="moderation_logs")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="media_moderation_actions")
    decision = models.CharField(max_length=10, choices=Decision.choices)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.media_id}: {self.decision}"
