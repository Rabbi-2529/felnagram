"""Context processors for the admin dashboard (A9) and storefront settings."""
import re

from catalog.models import Review
from orders.models import Order, OrderStatus

from .models import StoreSetting


def badges(request):
    user = getattr(request, 'user', None)
    if not (user and user.is_authenticated and user.is_staff):
        return {}
    return {
        'dash_pending_orders': Order.objects.filter(status=OrderStatus.PENDING).count(),
        'dash_pending_reviews': Review.objects.filter(is_approved=False).count(),
    }


def store(request):
    """Expose editable store settings (announcement, contact) to the storefront."""
    try:
        s = StoreSetting.load()
    except Exception:
        return {}
    return {
        'STORE': s,
        'STORE_WA': re.sub(r'\D', '', s.support_phone or ''),
    }
