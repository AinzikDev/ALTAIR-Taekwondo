from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from club.models import AthleteProfile


@receiver(post_save, sender=get_user_model())
def create_athlete_profile(sender, instance, created, **kwargs):
    if created and instance.role == sender.Role.ATHLETE:
        AthleteProfile.objects.get_or_create(user=instance)
