"""Authenticate by email address (used by the custom admin login)."""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailBackend(ModelBackend):
    """Allow `authenticate(username=<email>, password=...)` to match on email.

    Kept alongside the default ModelBackend so username login (e.g. Django's
    own /admin/) keeps working too.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        email = kwargs.get('email') or username
        if not email or password is None:
            return None
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            # Run the hasher once to reduce timing differences.
            User().set_password(password)
            return None
        except User.MultipleObjectsReturned:
            user = User.objects.filter(email__iexact=email).order_by('id').first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
