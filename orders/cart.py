"""Session-based shopping cart (Phase 5).

Stores { variant_id(str): quantity } in the session. Variant-aware: each entry
is a specific Product + Colour + Size.
"""
from decimal import Decimal

from django.conf import settings

from catalog.models import ProductVariant


class Cart:
    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if cart is None:
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.cart = cart

    def _save(self):
        self.session[settings.CART_SESSION_ID] = self.cart
        self.session.modified = True

    def add(self, variant_id, quantity=1, replace=False):
        vid = str(variant_id)
        current = self.cart.get(vid, 0)
        self.cart[vid] = quantity if replace else current + quantity
        if self.cart[vid] <= 0:
            self.cart.pop(vid, None)
        self._save()

    def set_quantity(self, variant_id, quantity):
        self.add(variant_id, quantity, replace=True)

    def remove(self, variant_id):
        self.cart.pop(str(variant_id), None)
        self._save()

    def clear(self):
        self.session[settings.CART_SESSION_ID] = {}
        self.session.pop('coupon', None)
        self.session.modified = True

    def _variants(self):
        ids = [int(i) for i in self.cart.keys()]
        return ProductVariant.objects.filter(id__in=ids).select_related(
            'product', 'color', 'size')

    def __iter__(self):
        for v in self._variants():
            qty = self.cart.get(str(v.id), 0)
            yield {
                'variant': v,
                'quantity': qty,
                'unit_price': v.price,
                'line_total': v.price * qty,
            }

    def __len__(self):
        return sum(self.cart.values())

    @property
    def subtotal(self):
        return sum((v.price * self.cart.get(str(v.id), 0) for v in self._variants()),
                   Decimal('0'))

    @property
    def shipping_fee(self):
        if not self.cart:
            return Decimal('0')
        try:
            from dashboard.models import StoreSetting
            return StoreSetting.load().shipping_for(self.subtotal)
        except Exception:
            return Decimal(settings.SHIPPING_FLAT_FEE)

    # --- Coupons (Phase 10) ---
    @property
    def coupon_code(self):
        return self.session.get('coupon')

    @property
    def coupon(self):
        from .models import Coupon
        code = self.coupon_code
        if not code:
            return None
        return Coupon.objects.filter(code=code).first()

    def apply_coupon(self, code):
        self.session['coupon'] = code
        self.session.modified = True

    def clear_coupon(self):
        self.session.pop('coupon', None)
        self.session.modified = True

    @property
    def discount(self):
        c = self.coupon
        if not c:
            return Decimal('0')
        ok, _ = c.is_valid(self.subtotal)
        return c.discount_for(self.subtotal) if ok else Decimal('0')

    @property
    def total(self):
        return self.subtotal - self.discount + self.shipping_fee
