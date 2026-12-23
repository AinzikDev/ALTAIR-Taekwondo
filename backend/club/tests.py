from io import BytesIO
import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from .models import (
    Achievement,
    AthleteProfile,
    Coach,
    Competition,
    CompetitionResult,
    MediaItem,
)

User = get_user_model()


def valid_jpeg():
    buffer = BytesIO()
    Image.new("RGB", (2, 2), color=(200, 30, 30)).save(buffer, format="JPEG")
    return SimpleUploadedFile("training.jpg", buffer.getvalue(), content_type="image/jpeg")


class PublicAthleteVisibilityTests(APITestCase):
    def setUp(self):
        self.child = User.objects.create_user(username="child", password="ExamplePass123!", first_name="Алия")
        self.child_profile = self.child.athlete_profile
        self.child_profile.age_category = AthleteProfile.Category.CHILD
        self.child_profile.is_public = True
        self.child_profile.save()

        self.adult = User.objects.create_user(username="adult", password="ExamplePass123!", first_name="Айбек")
        self.adult_profile = self.adult.athlete_profile
        self.adult_profile.age_category = AthleteProfile.Category.ADULT
        self.adult_profile.is_public = True
        self.adult_profile.save()

    def test_child_profile_is_not_public_without_guardian_consent(self):
        response = self.client.get("/api/v1/athletes/")
        ids = [row["id"] for row in response.data["results"]]
        self.assertIn(self.adult_profile.id, ids)
        self.assertNotIn(self.child_profile.id, ids)

    def test_child_profile_can_be_public_after_guardian_consent(self):
        self.child_profile.guardian_publication_consent = True
        self.child_profile.save()
        response = self.client.get("/api/v1/athletes/")
        ids = [row["id"] for row in response.data["results"]]
        self.assertIn(self.child_profile.id, ids)

    def test_unknown_age_profile_is_not_public_without_guardian_consent(self):
        self.adult_profile.age_category = ""
        self.adult_profile.save()
        response = self.client.get("/api/v1/athletes/")
        ids = [row["id"] for row in response.data["results"]]
        self.assertNotIn(self.adult_profile.id, ids)

    def test_anonymous_visitor_cannot_create_athlete_profile(self):
        response = self.client.post("/api/v1/athletes/", {"bio": "Not allowed"})
        self.assertIn(response.status_code, {401, 403})

    def test_competition_and_achievement_serialize_child_name_only_with_consent(self):
        competition = Competition.objects.create(title="Test competition", date="2026-01-01", is_published=True)
        CompetitionResult.objects.create(
            competition=competition,
            athlete=self.child_profile,
            place=1,
            medal=CompetitionResult.Medal.GOLD,
        )
        Achievement.objects.create(title="Test achievement", athlete=self.child_profile, is_published=True)

        competitions = self.client.get("/api/v1/competitions/").data["results"]
        achievements = self.client.get("/api/v1/achievements/").data["results"]
        self.assertEqual(competitions[0]["results"], [])
        self.assertIsNone(achievements[0]["athlete"])
        self.assertIsNone(achievements[0]["athlete_name"])


class AccountAndModerationTests(APITestCase):
    def setUp(self):
        cache.clear()
        temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_media.cleanup)
        media_settings = override_settings(MEDIA_ROOT=temporary_media.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)

    def test_legacy_registration_endpoint_cannot_bypass_coach_approval(self):
        response = self.client.post(
            "/api/v1/auth/register/",
            {
                "username": "new-athlete",
                "email": "athlete@example.com",
                "first_name": "Алия",
                "last_name": "Тестова",
                "password": "StrongPassword123!",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="new-athlete").exists())

    def test_jwt_login_rotates_and_blacklists_refresh_tokens(self):
        User.objects.create_user(username="jwt-athlete", password="test-password")
        login = self.client.post(
            "/api/v1/auth/token/",
            {"username": "jwt-athlete", "password": "test-password"},
        )
        self.assertEqual(login.status_code, 200)
        first_refresh = login.data["refresh"]

        rotated = self.client.post("/api/v1/auth/token/refresh/", {"refresh": first_refresh})
        self.assertEqual(rotated.status_code, 200)
        self.assertNotEqual(rotated.data["refresh"], first_refresh)
        self.assertEqual(
            self.client.post("/api/v1/auth/token/refresh/", {"refresh": first_refresh}).status_code,
            401,
        )

        blacklist = self.client.post(
            "/api/v1/auth/token/blacklist/",
            {"refresh": rotated.data["refresh"]},
        )
        self.assertEqual(blacklist.status_code, 200)

    def test_django_staff_flag_alone_does_not_grant_club_manager_api_access(self):
        staff_athlete = User.objects.create_user(
            username="staff-athlete",
            password="test-password",
            is_staff=True,
        )
        self.client.force_authenticate(staff_athlete)
        coach_response = self.client.post(
            "/api/v1/coaches/",
            {"full_name": "Unauthorized coach"},
        )
        schedule_response = self.client.post(
            "/api/v1/schedule/",
            {"weekday": 0, "starts_at": "09:00", "ends_at": "10:00"},
        )
        settings_response = self.client.patch("/api/v1/club/", {"name": "Unauthorized"})
        self.assertEqual(coach_response.status_code, 403)
        self.assertEqual(schedule_response.status_code, 403)
        self.assertEqual(settings_response.status_code, 403)

    def test_only_coach_can_manage_media_and_pending_uploads_are_private(self):
        user = User.objects.create_user(username="member", password="ExamplePass123!")
        user.athlete_profile.age_category = AthleteProfile.Category.ADULT
        user.athlete_profile.save()
        self.client.force_authenticate(user)
        denied_upload = self.client.post(
            "/api/v1/media/",
            {"title": "Training", "kind": "photo", "category": "training", "file": valid_jpeg()},
            format="multipart",
        )
        self.assertEqual(denied_upload.status_code, 403)
        media = MediaItem.objects.create(
            title="Training", kind=MediaItem.Kind.PHOTO, category=MediaItem.Category.TRAINING,
            file=valid_jpeg(), author=user,
        )
        self.assertEqual(media.status, MediaItem.Status.PENDING)
        self.assertEqual(media.file_type, "image/jpeg")
        self.assertGreater(media.file_size, 0)

        asset_path = f"/api/v1/assets/media/{media.id}/file/"
        self.assertEqual(self.client.get("/api/v1/media/?status=pending").data["count"], 0)
        self.assertEqual(self.client.get(asset_path).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(asset_path).status_code, 404)

        coach = User.objects.create_user(username="coach", password="ExamplePass123!", role=User.Role.COACH)
        self.client.force_authenticate(coach)
        edit = self.client.patch(f"/api/v1/media/{media.id}/", {"title": "Updated training"}, format="json")
        self.assertEqual(edit.status_code, 200)
        approved = self.client.post(f"/api/v1/media/{media.id}/moderate/", {"status": "approved"})
        self.assertEqual(approved.status_code, 200)
        self.client.force_authenticate(None)
        public_response = self.client.get(asset_path)
        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(public_response["X-Content-Type-Options"], "nosniff")
        public_response.close()
        self.client.force_authenticate(user)
        self.assertEqual(self.client.delete(f"/api/v1/media/{media.id}/").status_code, 403)
        self.client.force_authenticate(coach)
        self.assertEqual(self.client.delete(f"/api/v1/media/{media.id}/").status_code, 204)
        self.assertFalse(media.file.storage.exists(media.file.name))
        media.file.close()

    def test_child_media_stays_private_even_if_moderated_without_consent(self):
        user = User.objects.create_user(username="child-author", password="ExamplePass123!")
        athlete = user.athlete_profile
        athlete.age_category = AthleteProfile.Category.CHILD
        athlete.save()
        media = MediaItem.objects.create(
            title="Child training",
            kind=MediaItem.Kind.PHOTO,
            category=MediaItem.Category.TRAINING,
            file=valid_jpeg(),
            author=user,
            athlete=athlete,
            status=MediaItem.Status.APPROVED,
        )
        response = self.client.get(f"/api/v1/assets/media/{media.id}/file/")
        self.assertEqual(response.status_code, 404)
        media.file.close()

    def test_athlete_media_upload_requires_adult_classification_or_guardian_consent(self):
        user = User.objects.create_user(username="young-member", password="ExamplePass123!")
        user.athlete_profile.age_category = AthleteProfile.Category.CHILD
        user.athlete_profile.save()
        self.client.force_authenticate(user)
        image = valid_jpeg()
        response = self.client.post(
            "/api/v1/media/",
            {"title": "Training", "kind": "photo", "category": "training", "file": image},
            format="multipart",
        )
        self.assertEqual(response.status_code, 403)

    def test_athlete_cannot_attach_upload_to_another_athlete(self):
        user = User.objects.create_user(username="owner", password="test-password")
        user.athlete_profile.age_category = AthleteProfile.Category.ADULT
        user.athlete_profile.save()
        other = User.objects.create_user(username="other", password="test-password")
        other.athlete_profile.age_category = AthleteProfile.Category.ADULT
        other.athlete_profile.save()
        self.client.force_authenticate(user)
        response = self.client.post(
            "/api/v1/media/",
            {
                "title": "Training",
                "kind": "photo",
                "category": "training",
                "athlete": other.athlete_profile.id,
                "file": valid_jpeg(),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(MediaItem.objects.exists())

    def test_athlete_can_submit_achievement_but_cannot_publish_it(self):
        user = User.objects.create_user(username="achiever", password="ExamplePass123!")
        self.client.force_authenticate(user)
        response = self.client.post(
            "/api/v1/achievements/",
            {"title": "Tournament result", "description": "Submitted for review", "is_published": True},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        achievement = Achievement.objects.get()
        self.assertEqual(achievement.athlete.user_id, user.id)
        self.assertFalse(achievement.is_published)

        own_submissions = self.client.get("/api/v1/achievements/?mine=true")
        self.assertEqual(own_submissions.data["count"], 1)

    def test_athlete_profile_photo_is_private_until_staff_reapproves_profile(self):
        user = User.objects.create_user(username="photo-owner", password="test-password")
        athlete = user.athlete_profile
        athlete.age_category = AthleteProfile.Category.ADULT
        athlete.is_public = True
        athlete.save()
        self.client.force_authenticate(user)
        response = self.client.patch(
            f"/api/v1/athletes/{athlete.id}/",
            {"profile_photo": valid_jpeg()},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        athlete.refresh_from_db()
        self.assertFalse(athlete.is_public)
        self.client.force_authenticate(None)
        self.assertEqual(
            self.client.get(f"/api/v1/assets/athletes/{athlete.id}/profile_photo/").status_code,
            404,
        )
        athlete.profile_photo.close()

    def test_assistant_cannot_manage_or_view_unpublished_media(self):
        assistant = User.objects.create_user(username="coach-helper", password="ExamplePass123!", role=User.Role.ASSISTANT_COACH)
        coach = Coach.objects.create(full_name="Assistant Coach", position=Coach.Position.ASSISTANT, user=assistant)
        assigned_user = User.objects.create_user(username="assigned-athlete", password="ExamplePass123!")
        assigned = assigned_user.athlete_profile
        assigned.coach = coach
        assigned.age_category = AthleteProfile.Category.ADULT
        assigned.save()
        other_user = User.objects.create_user(username="other-athlete", password="ExamplePass123!")
        other = other_user.athlete_profile
        other.age_category = AthleteProfile.Category.ADULT
        other.save()

        def make_pending(athlete, author):
            return MediaItem.objects.create(
                title=f"Media for {athlete.user.username}",
                kind=MediaItem.Kind.PHOTO,
                category=MediaItem.Category.TRAINING,
                file=valid_jpeg(),
                author=author,
                athlete=athlete,
            )

        assigned_media = make_pending(assigned, assigned_user)
        other_media = make_pending(other, other_user)
        self.client.force_authenticate(assistant)
        response = self.client.get("/api/v1/media/?status=pending")
        visible_ids = [item["id"] for item in response.data["results"]]
        self.assertNotIn(assigned_media.id, visible_ids)
        self.assertNotIn(other_media.id, visible_ids)

        approved = self.client.post(f"/api/v1/media/{assigned_media.id}/moderate/", {"status": "approved"})
        self.assertEqual(approved.status_code, 403)
        upload = self.client.post(
            "/api/v1/media/",
            {"title": "Training", "kind": "photo", "category": "training", "file": valid_jpeg()},
            format="multipart",
        )
        self.assertEqual(upload.status_code, 403)
        forbidden = self.client.post(f"/api/v1/media/{other_media.id}/moderate/", {"status": "approved"})
        self.assertIn(forbidden.status_code, {403, 404})
        assigned_media.file.close()
        other_media.file.close()


class PublicStatsAndBootstrapTests(APITestCase):
    def test_public_stats_count_only_public_consent_eligible_data(self):
        coach = Coach.objects.create(full_name="Public Coach", is_public=True)
        Coach.objects.create(full_name="Private Coach", is_public=False)
        adult = User.objects.create_user(username="stats-adult", password="test-password")
        adult_profile = adult.athlete_profile
        adult_profile.age_category = AthleteProfile.Category.ADULT
        adult_profile.is_public = True
        adult_profile.save()
        child = User.objects.create_user(username="stats-child", password="test-password")
        child.athlete_profile.age_category = AthleteProfile.Category.CHILD
        child.athlete_profile.is_public = True
        child.athlete_profile.save()
        competition = Competition.objects.create(title="Published", date="2026-01-01", is_published=True)
        Competition.objects.create(title="Unpublished", date="2026-01-02")
        CompetitionResult.objects.create(
            competition=competition,
            athlete=adult_profile,
            medal=CompetitionResult.Medal.GOLD,
        )
        CompetitionResult.objects.create(
            competition=competition,
            athlete=child.athlete_profile,
            medal=CompetitionResult.Medal.SILVER,
        )

        response = self.client.get("/api/v1/stats/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"athletes": 1, "coaches": 1, "competitions": 1, "medals": 1})
        self.assertTrue(coach.pk)

    def test_bootstrap_supplies_editable_coach_facts_and_preserves_edits(self):
        coach = Coach.objects.create(
            full_name="Жакшылыков Санжар Бакытович",
            dan="4 дан",
            experience_years=12,
            birth_year=1998,
        )
        call_command("bootstrap_club")
        coach.refresh_from_db()
        self.assertEqual((coach.dan, coach.experience_years, coach.birth_year), ("4 дан", 12, 1998))

        coach.dan = ""
        coach.experience_years = None
        coach.birth_year = None
        coach.save()
        call_command("bootstrap_club")
        coach.refresh_from_db()
        self.assertEqual((coach.dan, coach.experience_years, coach.birth_year), ("3 дан", 10, 1999))
