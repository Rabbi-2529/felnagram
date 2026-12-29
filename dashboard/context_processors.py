"""Sidebar badge counts for the admin dashboard (Phase A9)."""
from catalog.models import Review
from orders.models import Order, OrderStatus


def badges(request):
    user = getattr(request, 'user', None)
    if not (user and user.is_authenticated and user.is_staff):
        return {}
    return {
        'dash_pending_orders': Order.objects.filter(status=OrderStatus.PENDING).count(),
        'dash_pending_reviews': Review.objects.filter(is_approved=False).count(),
    }
