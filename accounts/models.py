"""Accounts — customer profile, saved addresses, wishlist (Phase 6)."""
from django.conf import settings
from django.db import models


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Profile(TimeStamped):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile'
    )
    phone = models.CharField(max_length=30, blank=True)
    # Select2 single-selects on the profile form
    country = models.CharField(max_length=60, blank=True, default='Bangladesh')
    city = models.CharField(max_length=60, blank=True)

    def __str__(self):
        return f'Profile<{self.user}>'


class Address(TimeStamped):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='addresses'
    )
    label = models.CharField(max_length=40, default='Home',
                             help_text='e.g. Home, Office')
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    line1 = models.CharField('Address line 1', max_length=200)
    line2 = models.CharField('Address line 2', max_length=200, blank=True)
    city = models.CharField(max_length=60)
    district = models.CharField(max_length=60, blank=True)
    postcode = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=60, default='Bangladesh')
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ['-is_default', '-updated_at']
        verbose_name_plural = 'Addresses'

    def __str__(self):
        return f'{self.label}: {self.full_name}, {self.city}'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Only one default per user.
        if self.is_default:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(
                is_default=False)

    @property
    def one_line(self):
        parts = [self.line1, self.line2, self.city, self.district,
                 self.postcode, self.country]
        return ', '.join(p for p in parts if p)


class WishlistItem(TimeStamped):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wishlist'
    )
    product = models.ForeignKey(
        'catalog.Product', on_delete=models.CASCADE, related_name='wishlisted_by'
    )

    class Meta:
        unique_together = [('user', 'product')]
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} ♥ {self.product}'
