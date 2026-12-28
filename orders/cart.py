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
        return Decimal(settings.SHIPPING_FLAT_FEE) if self.cart else Decimal('0')

    @property
    def total(self):
        return self.subtotal + self.shipping_fee
