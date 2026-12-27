import math
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinLengthValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

MIN_OPTIONS = 2
MAX_OPTIONS = 5
DURATIONS = [(15, "15 dakika"), (60, "1 saat"), (1440, "1 gün")]
DEFAULT_DURATION = 60


def open_filter():
    """Süresi dolmamış anketler. Süre seçenekleri az olduğu için her biri ayrı koşul."""
    now = timezone.now()
    condition = models.Q()
    for minutes, _ in DURATIONS:
        condition |= models.Q(duration_minutes=minutes, created_at__gt=now - timedelta(minutes=minutes))
    return condition


class Poll(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="polls",
        verbose_name="sahibi",
    )
    question = models.CharField("soru", max_length=160, validators=[MinLengthValidator(5)])
    created_at = models.DateTimeField("oluşturulma", auto_now_add=True, db_index=True)
    duration_minutes = models.PositiveSmallIntegerField(
        "süre", choices=DURATIONS, default=DEFAULT_DURATION, db_default=DEFAULT_DURATION
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "anket"
        verbose_name_plural = "anketler"

    def __str__(self):
        return self.question

    def get_absolute_url(self):
        return reverse("polls:detail", args=[self.pk])

    @property
    def is_just_created(self):
        return timezone.now() - self.created_at < timedelta(minutes=1)

    @property
    def closes_at(self):
        return self.created_at + timedelta(minutes=self.duration_minutes)

    @property
    def is_open(self):
        return timezone.now() < self.closes_at

    @property
    def time_left(self):
        minutes = max(0, math.ceil((self.closes_at - timezone.now()).total_seconds() / 60))
        return f"{minutes} dk kaldı" if minutes <= 60 else f"{math.ceil(minutes / 60)} saat kaldı"


class Option(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="options", verbose_name="anket")
    text = models.CharField("metin", max_length=60)
    position = models.PositiveSmallIntegerField(
        "sıra", validators=[MinValueValidator(1), MaxValueValidator(MAX_OPTIONS)]
    )

    class Meta:
        ordering = ["position"]
        verbose_name = "seçenek"
        verbose_name_plural = "seçenekler"
        constraints = [
            models.UniqueConstraint(fields=["poll", "position"], name="option_unique_position"),
            models.CheckConstraint(
                condition=models.Q(position__gte=1, position__lte=MAX_OPTIONS),
                name="option_position_range",
            ),
        ]

    def __str__(self):
        return self.text


class Vote(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="votes", verbose_name="anket")
    option = models.ForeignKey(Option, on_delete=models.CASCADE, related_name="votes", verbose_name="seçenek")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="votes",
        verbose_name="üye",
    )
    guest_token = models.UUIDField("misafir kimliği", null=True, blank=True)
    created_at = models.DateTimeField("oylanma", auto_now_add=True)

    class Meta:
        verbose_name = "oy"
        verbose_name_plural = "oylar"
        constraints = [
            models.UniqueConstraint(
                fields=["poll", "user"],
                condition=models.Q(user__isnull=False),
                name="vote_unique_user",
            ),
            models.UniqueConstraint(
                fields=["poll", "guest_token"],
                condition=models.Q(guest_token__isnull=False),
                name="vote_unique_guest",
            ),
            models.CheckConstraint(
                condition=models.Q(user__isnull=False, guest_token__isnull=True)
                | models.Q(user__isnull=True, guest_token__isnull=False),
                name="vote_user_xor_guest",
            ),
        ]


class Comment(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="comments", verbose_name="anket")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comments", verbose_name="üye"
    )
    text = models.CharField("yorum", max_length=300)
    # Tek seviye: cevaba verilen cevap da aynı ana yorumun altında durur.
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies", verbose_name="cevaplanan"
    )
    created_at = models.DateTimeField("yazılma", auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "yorum"
        verbose_name_plural = "yorumlar"

    def __str__(self):
        return self.text[:50]
