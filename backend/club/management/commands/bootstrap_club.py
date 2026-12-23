from datetime import time

from django.core.management.base import BaseCommand

from club.models import ClubSettings, Coach, TrainingSession


class Command(BaseCommand):
    help = "Creates ALTAIR's initial club and head-coach records from the supplied facts."

    def handle(self, *args, **options):
        coach, created = Coach.objects.get_or_create(
            full_name="Жакшылыков Санжар Бакытович",
            defaults={
                "position": Coach.Position.HEAD,
                "club_name": "ALTAIR",
                "federation": "GTF Taekwon-Do Federation of Kyrgyzstan",
                "dan": "3 дан",
                "birth_year": 1999,
                "experience_years": 10,
                "phone": "+996 709 993 011",
                "email": "",
                "interview_url": "https://www.youtube.com/watch?v=iwyJFrb-92U",
                "profile_source_url": "https://gtf.kg/en/trainers",
            },
        )
        preliminary_facts = {
            "dan": "3 дан",
            "birth_year": 1999,
            "experience_years": 10,
        }
        changed_fields = [
            field for field, value in preliminary_facts.items()
            if getattr(coach, field) in (None, "")
        ]
        if changed_fields:
            for field in changed_fields:
                setattr(coach, field, preliminary_facts[field])
            coach.save(update_fields=changed_fields)
        if not coach.phone:
            coach.phone = "+996709993011"
            coach.save(update_fields=["phone"])
        club, _ = ClubSettings.objects.get_or_create(
            name="ALTAIR",
            defaults={
                "head_coach": coach,
                "address": "Школа №40, ул. Каховская, 35; ул. Скрябина, 78/1",
                "phone": "0709993011",
                "whatsapp_url": "https://wa.me/996709993011",
                "opening_hours": "Школа №40: понедельник, среда, пятница в 18:30. Ул. Скрябина, 78/1: вторник, четверг, суббота в 19:00.",
            },
        )
        if club.head_coach_id is None:
            club.head_coach = coach
            club.save(update_fields=["head_coach", "updated_at"])
        club_updates = []
        if club.address != "Школа №40, ул. Каховская, 35; ул. Скрябина, 78/1":
            club.address = "Школа №40, ул. Каховская, 35; ул. Скрябина, 78/1"
            club_updates.append("address")
        if club.phone != "0709 993 011":
            club.phone = "0709 993 011"
            club_updates.append("phone")
        if not club.whatsapp_url:
            club.whatsapp_url = "https://wa.me/996709993011"
            club_updates.append("whatsapp_url")
        if club.opening_hours != "Школа №40: понедельник, среда, пятница в 18:30. Ул. Скрябина, 78/1: вторник, четверг, суббота в 19:00.":
            club.opening_hours = "Школа №40: понедельник, среда, пятница в 18:30. Ул. Скрябина, 78/1: вторник, четверг, суббота в 19:00."
            club_updates.append("opening_hours")
        if club_updates:
            club.save(update_fields=[*club_updates, "updated_at"])
        assistant_names = (
            "Шербекова Айназик",
            "Абдиллажанова Асема",
            "Касымбекова Айпери",
            "Жарашбеков Мурас",
            "Сабиев Нурмухаммед",
            "Сатегова Жансая",
            "Есенов Чынгыз",
        )
        for assistant_name in assistant_names:
            Coach.objects.get_or_create(
                full_name=assistant_name,
                defaults={"position": Coach.Position.ASSISTANT, "club_name": "ALTAIR"},
            )
        venue_kakhovskaya = "Школа №40, ул. Каховская, 35"
        venue_skryabina = "ул. Скрябина, 78/1"
        TrainingSession.objects.filter(
            venue=venue_kakhovskaya,
            weekday__in=(0, 2, 3),
            age_group__in=("Младший состав", "Старший состав"),
        ).update(is_published=False)
        TrainingSession.objects.filter(
            weekday__in=(1, 3, 5),
            starts_at=time(19, 0),
            age_group="Общий состав",
            venue="г. Бишкек, улица Скрябина, 78/1",
        ).update(is_published=False)
        for weekday, starts_at, ends_at, venue in (
            (0, time(18, 30), time(20, 0), venue_kakhovskaya),
            (1, time(19, 0), time(20, 30), venue_skryabina),
            (2, time(18, 30), time(20, 0), venue_kakhovskaya),
            (3, time(19, 0), time(20, 30), venue_skryabina),
            (4, time(18, 30), time(20, 0), venue_kakhovskaya),
            (5, time(19, 0), time(20, 30), venue_skryabina),
        ):
            TrainingSession.objects.update_or_create(
                weekday=weekday,
                starts_at=starts_at,
                age_group="Общий состав",
                defaults={
                    "ends_at": ends_at,
                    "group_name": "Общий состав",
                    "coach": coach,
                    "venue": venue,
                    "is_published": True,
                },
            )
        message = "Created" if created else "Already exists"
        self.stdout.write(self.style.SUCCESS(f"{message}: initial coach profile and club settings are ready."))
