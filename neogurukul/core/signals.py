# core/signals.py
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Profile

User = get_user_model()

@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    # Create only if missing (avoid duplicates)
    if created:
        Profile.objects.get_or_create(user=instance)
    else:
        # only save if profile exists
        if hasattr(instance, "profile"):
            instance.profile.save()
