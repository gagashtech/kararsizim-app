from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models

from .fields import LowercaseCharField, LowercaseEmailField

username_validator = RegexValidator(
    regex=r"^[a-z0-9_]{3,20}\Z",
    message="Kullanıcı adı 3-20 karakter olmalı; sadece a-z, 0-9 ve _ kullanabilirsin.",
)


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, username, password, **extra_fields):
        if not email:
            raise ValueError("E-posta zorunlu.")
        if not username:
            raise ValueError("Kullanıcı adı zorunlu.")
        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, username, password, **extra_fields)

    def create_superuser(self, email, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields["is_staff"] is not True or extra_fields["is_superuser"] is not True:
            raise ValueError("Yöneticide is_staff ve is_superuser True olmalı.")
        return self._create_user(email, username, password, **extra_fields)


class User(AbstractUser):
    email = LowercaseEmailField(
        "e-posta",
        unique=True,
        error_messages={"unique": "Bu e-posta zaten kayıtlı."},
    )
    username = LowercaseCharField(
        "kullanıcı adı",
        max_length=20,
        unique=True,
        validators=[username_validator],
        error_messages={"unique": "Bu kullanıcı adı alınmış."},
    )

    is_bot = models.BooleanField("bot", default=False, db_default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    objects = UserManager()

    def __str__(self):
        # E-posta sızmasın diye her yerde kullanıcı adı gösterilir.
        return self.username


class LoginFailure(models.Model):
    """Parola tahminini yavaşlatmak için hatalı giriş kayıtları."""

    email = models.CharField(max_length=254, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
