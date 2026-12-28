from django.conf import settings

from .models import Department


def brand(request):
    """Expose Felnagram brand config + top nav to every template."""
    return {
        'BRAND': settings.FELNAGRAM_BRAND,
        'nav_departments': Department.objects.filter(is_active=True),
    }
