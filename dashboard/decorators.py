"""Access control for the custom admin dashboard."""
from functools import wraps

from django.shortcuts import redirect
from django.urls import reverse


def staff_required(view):
    """Only staff users may reach dashboard pages; others go to its login."""
    @wraps(view)
    def _wrapped(request, *args, **kwargs):
        u = request.user
        if not (u.is_authenticated and u.is_staff):
            return redirect(f"{reverse('dashboard:login')}?next={request.path}")
        return view(request, *args, **kwargs)
    return _wrapped
