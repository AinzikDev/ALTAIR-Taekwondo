from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from club.models import AthleteProfile
from .models import RegistrationApplication
from .services import notify_trainer_of_application

User = get_user_model()


class RegistrationFlowTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.registration = {
            "first_name": "Алия",
            "last_name": "Тестова",
            "phone": "+996 (700) 123-456",
            "password": "K1ckboxing!Blue-Training-928",
            "password_confirm": "K1ckboxing!Blue-Training-928",
        }

    @patch("accounts.views.notify_trainer_of_application")
    def test_registration_saves_hashed_password_and_pending_application(self, notify):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/api/v1/auth/register/", self.registration, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["access"])
        self.assertTrue(response.data["refresh"])
        self.assertEqual(response.data["role"], User.Role.APPLICANT)
        self.assertEqual(response.data["registration_status"], RegistrationApplication.Status.PENDING)
        self.assertEqual(response.data["phone"], "+996700123456")
        user = User.objects.get(phone="+996700123456")
        self.assertNotEqual(user.password, self.registration["password"])
        self.assertTrue(user.check_password(self.registration["password"]))
        self.assertFalse(AthleteProfile.objects.filter(user=user).exists())
        notify.assert_called_once()

    def test_password_confirmation_and_strength_are_validated(self):
        mismatch = {**self.registration, "password_confirm": "DifferentPassword123!"}
        weak = {**self.registration, "password": "123", "password_confirm": "123"}
        self.assertEqual(self.client.post("/api/v1/auth/register/", mismatch, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/v1/auth/register/", weak, format="json").status_code, 400)
        self.assertFalse(User.objects.exists())

    @patch("accounts.views.notify_trainer_of_application")
    def test_duplicate_phone_does_not_create_another_application_and_can_log_in(self, notify):
        with self.captureOnCommitCallbacks(execute=True):
            created = self.client.post("/api/v1/auth/register/", self.registration, format="json")
        duplicate = self.client.post("/api/v1/auth/register/", self.registration, format="json")
        login = self.client.post(
            "/api/v1/auth/token/",
            {"username": "996700123456", "password": self.registration["password"]},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(RegistrationApplication.objects.count(), 1)
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.data["access"])

    @patch("accounts.views.notify_trainer_of_application")
    def test_coach_can_approve_and_athlete_gets_profile_and_status(self, notify):
        with self.captureOnCommitCallbacks(execute=True):
            registered = self.client.post("/api/v1/auth/register/", self.registration, format="json")
        applicant = User.objects.get(pk=registered.data["id"])
        application = applicant.registration_application
        self.client.force_authenticate(applicant)
        self.assertEqual(self.client.get("/api/v1/registration-applications/").status_code, 403)
        self.client.patch("/api/v1/auth/me/", {"role": "coach", "phone": "+996999999999"}, format="json")
        applicant.refresh_from_db()
        self.assertEqual(applicant.role, User.Role.APPLICANT)
        self.assertEqual(applicant.phone, "+996700123456")

        coach = User.objects.create_user(
            username="coach", password="SecureCoachPassword-873!", role=User.Role.COACH
        )
        self.client.force_authenticate(coach)
        listed = self.client.get("/api/v1/registration-applications/?status=PENDING&search=996700")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["count"], 1)
        self.assertEqual(listed.data["results"][0]["phone"], "+996700123456")
        summary = self.client.get("/api/v1/registration-applications/summary/")
        self.assertEqual(summary.data["pending"], 1)
        approved = self.client.post(
            f"/api/v1/registration-applications/{application.id}/review/",
            {"status": RegistrationApplication.Status.APPROVED},
            format="json",
        )
        applicant.refresh_from_db()
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(applicant.role, User.Role.ATHLETE)
        self.assertTrue(AthleteProfile.objects.filter(user=applicant).exists())
        roster = self.client.get("/api/v1/registration-applications/athletes/")
        self.assertEqual(roster.status_code, 200)
        self.assertEqual(roster.data["count"], 1)
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {registered.data['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").data["registration_status"], "APPROVED")

    @patch("accounts.views.notify_trainer_of_application")
    def test_rejected_applicant_does_not_receive_athlete_access(self, notify):
        with self.captureOnCommitCallbacks(execute=True):
            registered = self.client.post("/api/v1/auth/register/", self.registration, format="json")
        applicant = User.objects.get(pk=registered.data["id"])
        coach = User.objects.create_user(
            username="coach", password="SecureCoachPassword-873!", role=User.Role.COACH
        )
        self.client.force_authenticate(coach)
        result = self.client.post(
            f"/api/v1/registration-applications/{applicant.registration_application.id}/review/",
            {"status": RegistrationApplication.Status.REJECTED},
            format="json",
        )
        applicant.refresh_from_db()
        self.assertEqual(result.status_code, 200)
        self.assertEqual(applicant.role, User.Role.APPLICANT)
        self.assertFalse(AthleteProfile.objects.filter(user=applicant).exists())
        self.client.force_authenticate(applicant)
        self.assertEqual(self.client.get("/api/v1/auth/me/").data["registration_status"], "REJECTED")
        self.assertEqual(self.client.post("/api/v1/athletes/", {"bio": "forbidden"}).status_code, 403)

    def test_only_designated_coach_and_admin_can_open_coach_api(self):
        ordinary_coach = User.objects.create_user(
            username="another-coach", password="SecureCoachPassword-873!", role=User.Role.COACH
        )
        self.client.force_authenticate(ordinary_coach)
        self.assertEqual(self.client.get("/api/v1/registration-applications/").status_code, 403)
        designated = User.objects.create_user(
            username="coach", password="SecureCoachPassword-873!", role=User.Role.COACH
        )
        self.client.force_authenticate(designated)
        self.assertEqual(self.client.get("/api/v1/registration-applications/").status_code, 200)

    def test_initial_coach_command_is_idempotent_and_requires_password_change(self):
        with patch.dict("os.environ", {"INITIAL_COACH_PASSWORD": "Тренер2000!"}):
            call_command("setup_initial_coach")
            call_command("setup_initial_coach")
        coach = User.objects.get(username="coach")
        self.assertEqual(User.objects.filter(username="coach").count(), 1)
        self.assertEqual(coach.role, User.Role.COACH)
        self.assertTrue(coach.check_password("Тренер2000!"))
        self.assertTrue(coach.must_change_password)

    def test_temporary_password_is_limited_to_password_change_then_cleared(self):
        coach = User.objects.create_user(
            username="coach", password="Тренер2000!", role=User.Role.COACH, must_change_password=True
        )
        login = self.client.post(
            "/api/v1/auth/token/", {"username": "coach", "password": "Тренер2000!"}, format="json"
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        self.assertEqual(self.client.get("/api/v1/registration-applications/").status_code, 401)
        changed = self.client.post(
            "/api/v1/auth/password/change/",
            {
                "current_password": "Тренер2000!",
                "new_password": "NewCoachPassword-584!",
                "password_confirm": "NewCoachPassword-584!",
            },
            format="json",
        )
        coach.refresh_from_db()
        self.assertEqual(changed.status_code, 200)
        self.assertFalse(coach.must_change_password)
        self.assertEqual(self.client.get("/api/v1/registration-applications/").status_code, 200)

    def test_google_auth_endpoint_is_removed(self):
        self.assertEqual(self.client.post("/api/v1/auth/google/", {}, format="json").status_code, 404)

    @override_settings(
        WHATSAPP_ACCESS_TOKEN="",
        WHATSAPP_PHONE_NUMBER_ID="",
        WHATSAPP_TRAINER_TO="",
        WHATSAPP_GRAPH_API_VERSION="",
        WHATSAPP_TEMPLATE_NAME="",
    )
    @patch("accounts.services.requests.post")
    def test_missing_whatsapp_configuration_does_not_block_registration(self, send_message):
        self.assertFalse(notify_trainer_of_application(None))
        send_message.assert_not_called()

    @override_settings(
        WHATSAPP_ACCESS_TOKEN="test-token",
        WHATSAPP_PHONE_NUMBER_ID="phone-id",
        WHATSAPP_TRAINER_TO="+996 700 000 000",
        WHATSAPP_GRAPH_API_VERSION="v99.0",
        WHATSAPP_TEMPLATE_NAME="altair_new_registration",
        WHATSAPP_TEMPLATE_LANGUAGE="ru",
        PUBLIC_SITE_URL="https://altair.example",
    )
    @patch("accounts.services.requests.post")
    def test_whatsapp_notification_uses_approved_template(self, send_message):
        send_message.return_value.raise_for_status.return_value = None
        application = SimpleNamespace(
            pk=7,
            user=SimpleNamespace(first_name="Алия", last_name="Тестова"),
            created_at=timezone.now(),
        )
        self.assertTrue(notify_trainer_of_application(application))
        payload = send_message.call_args.kwargs["json"]
        self.assertEqual(payload["type"], "template")
        self.assertEqual(payload["template"]["name"], "altair_new_registration")
        parameters = payload["template"]["components"][0]["parameters"]
        self.assertEqual(parameters[0]["text"], "Алия Тестова")
        self.assertTrue(parameters[1]["text"])
        self.assertEqual(parameters[2]["text"], "https://altair.example/coach/dashboard/")
