"""Orders — Order + OrderItem (Phase 5).

OrderItem snapshots the product name, variant (colour/size), SKU and unit price
at purchase time, so later catalog edits never rewrite order history.
"""
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models


class OrderStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    CONFIRMED = 'confirmed', 'Confirmed'
    PROCESSING = 'processing', 'Processing'
    SHIPPED = 'shipped', 'Shipped'
    DELIVERED = 'delivered', 'Delivered'
    CANCELLED = 'cancelled', 'Cancelled'


class PaymentMethod(models.TextChoices):
    COD = 'cod', 'Cash on Delivery'
    ONLINE = 'online', 'Online payment'


class Order(models.Model):
    order_number = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders',
    )

    # Shipping details (snapshot — not a FK, so address edits don't change orders)
    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)
    shipping_address = models.TextField()
    district = models.CharField(max_length=60, blank=True)
    thana = models.CharField(max_length=60, blank=True)
    city = models.CharField(max_length=60)

    # Money
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    coupon_code = models.CharField(max_length=30, blank=True)
    shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    payment_method = models.CharField(
        max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.COD)
    status = models.CharField(
        max_length=12, choices=OrderStatus.choices, default=OrderStatus.PENDING)
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)
    admin_note = models.TextField(blank=True)  # internal, staff-only

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.order_number

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = 'FG' + uuid.uuid4().hex[:8].upper()
        super().save(*args, **kwargs)

    def recalc(self, save=True):
        self.subtotal = sum((i.line_total for i in self.items.all()), Decimal('0'))
        self.total = (self.subtotal - (self.discount or Decimal('0'))
                      + (self.shipping_fee or Decimal('0')))
        if save:
            self.save(update_fields=['subtotal', 'total'])
        return self.total

    @property
    def item_count(self):
        return sum(i.quantity for i in self.items.all())


class Coupon(models.Model):
    """Discount code applied at cart/checkout (Phase 10)."""

    class Kind(models.TextChoices):
        PERCENT = 'percent', 'Percentage'
        FIXED = 'fixed', 'Fixed amount'

    code = models.CharField(max_length=30, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.PERCENT)
    value = models.DecimalField(max_digits=10, decimal_places=2,
                                help_text='Percent (e.g. 10) or fixed Taka amount.')
    min_spend = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    active = models.BooleanField(default=True)
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_to = models.DateTimeField(null=True, blank=True)
    max_uses = models.PositiveIntegerField(default=0, help_text='0 = unlimited.')
    used_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.code

    def is_valid(self, subtotal, now=None):
        from django.utils import timezone
        now = now or timezone.now()
        if not self.active:
            return False, 'This code is no longer active.'
        if self.valid_from and now < self.valid_from:
            return False, 'This code is not active yet.'
        if self.valid_to and now > self.valid_to:
            return False, 'This code has expired.'
        if self.max_uses and self.used_count >= self.max_uses:
            return False, 'This code has reached its usage limit.'
        if subtotal < self.min_spend:
            return False, f'Spend at least {self.min_spend} Tk to use this code.'
        return True, ''

    def discount_for(self, subtotal):
        from decimal import Decimal
        if self.kind == self.Kind.PERCENT:
            d = (subtotal * self.value / Decimal('100'))
        else:
            d = self.value
        return min(d, subtotal).quantize(Decimal('0.01'))


class PaymentStatus(models.TextChoices):
    INITIATED = 'initiated', 'Initiated'
    SUCCESS = 'success', 'Success'
    FAILED = 'failed', 'Failed'
    CANCELLED = 'cancelled', 'Cancelled'


class Payment(models.Model):
    """A payment attempt against an order (sandbox gateway in dev)."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments')
    gateway = models.CharField(max_length=40, default='sandbox')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_id = models.CharField(max_length=64, unique=True)
    status = models.CharField(
        max_length=12, choices=PaymentStatus.choices,
        default=PaymentStatus.INITIATED)
    raw_response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.transaction_id} ({self.status})'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    variant = models.ForeignKey(
        'catalog.ProductVariant', on_delete=models.SET_NULL, null=True,
        related_name='order_items',
    )
    # Snapshots
    product_name = models.CharField(max_length=200)
    sku = models.CharField(max_length=60)
    color = models.CharField(max_length=60, blank=True)
    size = models.CharField(max_length=40, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f'{self.product_name} ({self.color}/{self.size}) x{self.quantity}'

    @property
    def line_total(self):
        return self.unit_price * self.quantity


# ---------------------------------------------------------------- shipments (A4)
class Courier(models.TextChoices):
    MANUAL = 'manual', 'Manual / Other'
    STEADFAST = 'steadfast', 'Steadfast'
    PATHAO = 'pathao', 'Pathao'
    REDX = 'redx', 'RedX'


class ShipmentStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    IN_REVIEW = 'in_review', 'In review'
    PICKED = 'picked', 'Picked up'
    IN_TRANSIT = 'in_transit', 'In transit'
    DELIVERED = 'delivered', 'Delivered'
    PARTIAL = 'partial', 'Partially delivered'
    RETURNED = 'returned', 'Returned'
    CANCELLED = 'cancelled', 'Cancelled'
    UNKNOWN = 'unknown', 'Unknown'


class Shipment(models.Model):
    """A consignment handed to a courier for one order (Phase A4)."""

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='shipment')
    courier = models.CharField(max_length=20, choices=Courier.choices, default=Courier.MANUAL)
    consignment_id = models.CharField(max_length=80, blank=True)  # courier-side id
    tracking_code = models.CharField(max_length=80, blank=True)
    tracking_url = models.URLField(blank=True)
    status = models.CharField(max_length=15, choices=ShipmentStatus.choices,
                              default=ShipmentStatus.PENDING)
    cod_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)
    raw_response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_courier_display()} · {self.tracking_code or self.consignment_id or "—"}'
