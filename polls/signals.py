from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .voting import read_guest_token, transfer_guest_votes


@receiver(user_logged_in)
def move_guest_votes(sender, request, user, **kwargs):
    """Giriş ve kayıtta misafir oylarını hesaba aktarır."""
    token = read_guest_token(request) if request else None
    if token:
        transfer_guest_votes(token, user)
