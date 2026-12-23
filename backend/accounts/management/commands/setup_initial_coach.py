import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Create the initial coach account once, using INITIAL_COACH_PASSWORD from the environment."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        existing = User.objects.filter(username="coach").first()
        if existing:
            if existing.role != User.Role.COACH:
                raise CommandError("The username 'coach' already exists with another role; review it in Django Admin.")
            self.stdout.write(self.style.SUCCESS("Initial coach account already exists; credentials were not changed."))
            return

        password = os.environ.get("INITIAL_COACH_PASSWORD", "")
        if not password:
            raise CommandError("Set INITIAL_COACH_PASSWORD in the server environment before running this command.")
        user = User(username="coach", role=User.Role.COACH, must_change_password=True)
        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            raise CommandError("INITIAL_COACH_PASSWORD does not meet Django password requirements: " + "; ".join(exc.messages))
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS("Initial coach account created. The first login will require a password change."))
