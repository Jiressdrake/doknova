from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Appointment
from .services import invalidate_slots_cache


@receiver(post_delete, sender=Appointment)
def invalidate_cache_on_delete(sender, instance, **kwargs):
    invalidate_slots_cache(instance.professional)
