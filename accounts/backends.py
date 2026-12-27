from datetime import timedelta

from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from .models import LoginFailure

MAX_FAILURES = 5
WINDOW = timedelta(minutes=15)


class ThrottledBackend(ModelBackend):
    """Bir e-posta için 15 dakikada 5 hatalı denemeden sonra girişi bekletir (site ve /admin/)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = (username or kwargs.get("email") or "").strip().lower()[:254]
        if not email or password is None:
            return None
        recent = LoginFailure.objects.filter(email=email, created_at__gt=timezone.now() - WINDOW)
        if recent.count() >= MAX_FAILURES:
            raise PermissionDenied
        user = super().authenticate(request, username=email, password=password)
        if user is None:
            LoginFailure.objects.create(email=email)
        else:
            LoginFailure.objects.filter(email=email).delete()
        return user
