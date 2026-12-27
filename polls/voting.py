"""Oylama kuralları: misafir çerezi, oy kaydı ve sonuçların görünürlüğü."""

import uuid

from django.conf import settings
from django.db import IntegrityError, transaction

from .models import Vote

GUEST_COOKIE = "misafir"
GUEST_SALT = "polls.guest"
GUEST_MAX_AGE = 60 * 60 * 24 * 365


def read_guest_token(request):
    """Çerez yoksa veya imzası bozuksa None döner."""
    value = request.get_signed_cookie(GUEST_COOKIE, default=None, salt=GUEST_SALT)
    try:
        return uuid.UUID(value) if value else None
    except ValueError:
        return None


def set_guest_cookie(response, token):
    response.set_signed_cookie(
        GUEST_COOKIE,
        str(token),
        salt=GUEST_SALT,
        max_age=GUEST_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=not settings.DEBUG,
    )


def cast_vote(option, user=None, guest_token=None):
    """Oyu kaydeder. Bu ankete zaten oy verilmişse False döner."""
    try:
        with transaction.atomic():
            Vote.objects.create(poll_id=option.poll_id, option=option, user=user, guest_token=guest_token)
    except IntegrityError:
        return False
    return True


@transaction.atomic
def transfer_guest_votes(token, user):
    guest_votes = Vote.objects.filter(guest_token=token)
    # Hesap o ankette zaten oy verdiyse misafir oyu silinir.
    guest_votes.filter(poll__in=Vote.objects.filter(user=user).values("poll")).delete()
    guest_votes.update(user=user, guest_token=None)


def prepare_polls(polls, user, guest_token):
    """
    Anketlere gösterim bilgisi ekler. Oy sayıları yalnızca görme hakkı varsa
    "votes" ve "percent" olarak yazılır; yoksa şablona hiç ulaşmaz.
    """
    if user.is_authenticated:
        mine = Vote.objects.filter(user=user)
    elif guest_token:
        mine = Vote.objects.filter(guest_token=guest_token)
    else:
        mine = Vote.objects.none()
    chosen = dict(mine.filter(poll__in=[poll.pk for poll in polls]).values_list("poll_id", "option_id"))

    for poll in polls:
        poll.my_option_id = chosen.get(poll.pk)
        poll.show_results = (
            poll.my_option_id is not None
            or not poll.is_open  # süresi dolan anketin sonucu herkese açık
            or (user.is_authenticated and poll.owner_id == user.pk)
        )
        if not poll.show_results:
            continue
        options = poll.options.all()
        poll.total_votes = sum(option.vote_count for option in options)
        for option in options:
            option.votes_shown = option.vote_count
            option.percent = (
                int(option.vote_count * 100 / poll.total_votes + 0.5) if poll.total_votes else 0
            )
