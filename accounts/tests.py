from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .admin import UserCreateForm
from .models import User

PASSWORD = "deneme-Parola-42"


class UserModelTests(TestCase):
    def make_user(self, email="ali@x.com", username="ali"):
        return User.objects.create_user(email, username, PASSWORD)

    def test_email_and_username_are_stored_lowercase(self):
        user = self.make_user("Ali@X.com", "Ayse")
        user.refresh_from_db()
        self.assertEqual(user.email, "ali@x.com")
        self.assertEqual(user.username, "ayse")
        self.assertEqual(str(user), "ayse")

    def test_password_is_hashed(self):
        user = self.make_user()
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_email_is_unique_regardless_of_case(self):
        self.make_user("ali@x.com", "ali")
        with self.assertRaises(IntegrityError):
            self.make_user("ALI@x.com", "veli")

    def test_username_is_unique_regardless_of_case(self):
        self.make_user("a@x.com", "ayse")
        with self.assertRaises(IntegrityError):
            self.make_user("b@x.com", "AYSE")

    def test_email_and_username_are_required(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", "ali", PASSWORD)
        with self.assertRaises(ValueError):
            User.objects.create_user("ali@x.com", "", PASSWORD)

    def test_username_rules(self):
        for bad in ["ab", "a" * 21, "ali veli", "ayşe", "ali-1", "ali\n"]:
            with self.subTest(username=bad), self.assertRaises(ValidationError):
                User(email="a@x.com", username=bad, password="x").full_clean()
        for good in ["abc", "a" * 20, "Ali_42"]:
            with self.subTest(username=good):
                User(email="a@x.com", username=good, password="x").full_clean()

    def test_default_password_validators_apply(self):
        form = UserCreateForm(
            {"email": "a@x.com", "username": "ali", "password1": "123", "password2": "123",
             "usable_password": "true"}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_form_accepts_uppercase_username(self):
        form = UserCreateForm(
            {"email": "Ali@X.com", "username": "Ali", "password1": PASSWORD, "password2": PASSWORD,
             "usable_password": "true"}
        )
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual((user.email, user.username), ("ali@x.com", "ali"))

    def test_createsuperuser_and_admin_login_with_email(self):
        with self.settings(AUTH_PASSWORD_VALIDATORS=[]):
            import os
            from unittest import mock

            with mock.patch.dict(os.environ, {"DJANGO_SUPERUSER_PASSWORD": PASSWORD}):
                call_command("createsuperuser", email="Admin@X.com", username="Yonetici",
                             interactive=False, verbosity=0)
        user = User.objects.get(email="ADMIN@x.com")
        self.assertTrue(user.is_staff and user.is_superuser)
        self.assertEqual(user.username, "yonetici")
        response = self.client.post(
            reverse("admin:login") + "?next=/admin/",
            {"username": "ADMIN@x.com", "password": PASSWORD},
        )
        self.assertRedirects(response, "/admin/")

    def test_admin_user_pages_open(self):
        admin = User.objects.create_superuser("admin@x.com", "yonetici", PASSWORD)
        self.client.force_login(admin)
        for url in [
            reverse("admin:accounts_user_changelist"),
            reverse("admin:accounts_user_add"),
            reverse("admin:accounts_user_change", args=[admin.pk]),
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class HomePageTests(TestCase):
    def test_home_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<html lang="tr">')
        self.assertContains(response, "/static/css/style.css")
