"""Dashboard models — editable store settings (Phase A7)."""
from decimal import Decimal

from django.conf import settings
from django.db import models


class StoreSetting(models.Model):
    """A single row (pk=1) holding store-wide settings staff can edit."""

    shipping_flat_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('60'),
        help_text='Flat delivery charge added to every order.')
    free_shipping_threshold = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0'),
        help_text='Orders at or above this subtotal ship free. 0 disables it.')
    support_phone = models.CharField(max_length=40, blank=True)
    support_email = models.EmailField(blank=True)
    announcement = models.CharField(
        max_length=160, blank=True,
        help_text='Optional text shown in the storefront top bar.')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Store setting'

    def __str__(self):
        return 'Store settings'

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def shipping_for(self, subtotal):
        """Delivery fee for a given subtotal, honouring the free-ship threshold."""
        if self.free_shipping_threshold and subtotal >= self.free_shipping_threshold:
            return Decimal('0')
        return self.shipping_flat_fee
