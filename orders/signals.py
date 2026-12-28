"""Signals — email the customer when an order's status changes (Phase 7)."""
from django.db.models.signals import post_init, pre_save
from django.dispatch import receiver

from . import emails
from .models import Order


@receiver(post_init, sender=Order)
def _remember_status(sender, instance, **kwargs):
    instance._loaded_status = instance.status


@receiver(pre_save, sender=Order)
def _notify_on_status_change(sender, instance, **kwargs):
    if not instance.pk:
        return  # new order — handled by the placed-email in the view
    old = getattr(instance, '_loaded_status', None)
    if old is not None and old != instance.status:
        emails.send_status_update(instance)
