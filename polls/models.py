import math
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinLengthValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

MIN_OPTIONS = 2
MAX_OPTIONS = 5
POLL_LIFETIME = timedelta(minutes=60)


class Poll(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="polls",
        verbose_name="sahibi",
    )
    question = models.CharField("soru", max_length=160, validators=[MinLengthValidator(5)])
    created_at = models.DateTimeField("oluşturulma", auto_now_add=True, db_index=True)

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
    def is_open(self):
        return timezone.now() < self.created_at + POLL_LIFETIME

    @property
    def minutes_left(self):
        left = self.created_at + POLL_LIFETIME - timezone.now()
        return max(0, math.ceil(left.total_seconds() / 60))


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
