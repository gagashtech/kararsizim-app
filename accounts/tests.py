from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .admin import UserCreateForm
from .forms import LOGIN_ERROR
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


class RegisterTests(TestCase):
    url = reverse("accounts:register")

    def register(self, email="ali@x.com", username="ali", password=PASSWORD, password2=None, **extra):
        return self.client.post(self.url, {
            "email": email,
            "username": username,
            "password1": password,
            "password2": password if password2 is None else password2,
            **extra,
        })

    def test_page_has_all_fields(self):
        response = self.client.get(self.url)
        for name in ["email", "username", "password1", "password2"]:
            self.assertContains(response, f'for="id_{name}"')

    def test_register_logs_in(self):
        response = self.register("Ali@X.com", "Ali")
        self.assertRedirects(response, "/")
        user = User.objects.get()
        self.assertEqual((user.email, user.username), ("ali@x.com", "ali"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_used_email_and_username_are_rejected_regardless_of_case(self):
        User.objects.create_user("ali@x.com", "ayse", PASSWORD)
        response = self.register("ALI@x.com", "AYSE")
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "email", "Bu e-posta zaten kayıtlı.")
        self.assertFormError(response.context["form"], "username", "Bu kullanıcı adı alınmış.")
        self.assertContains(response, "Bu e-posta zaten kayıtlı.")
        self.assertContains(response, "Bu kullanıcı adı alınmış.")
        self.assertEqual(User.objects.count(), 1)

    def test_password_mismatch_and_weak_password_are_rejected(self):
        for kwargs in [{"password2": "baska-Parola-42"}, {"password": "123"}]:
            with self.subTest(**kwargs):
                response = self.register(**kwargs)
                self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(User.objects.exists())

    def test_safe_next_is_followed_and_kept_in_links(self):
        response = self.client.get(self.url + "?next=/anket/yeni/")
        self.assertContains(response, 'name="next" value="/anket/yeni/"')
        self.assertContains(response, "/giris/?next=/anket/yeni/")
        response = self.register(next="/anket/yeni/")
        self.assertRedirects(response, "/anket/yeni/", fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        for i, bad in enumerate(["https://kotu.example/", "//kotu.example/", "javascript:alert(1)"]):
            with self.subTest(next=bad):
                self.client.logout()
                self.assertNotContains(self.client.get(self.url, {"next": bad}), 'name="next"')
                response = self.register(f"a{i}@x.com", f"uye{i}", next=bad)
                self.assertRedirects(response, "/")

    def test_member_is_redirected_home(self):
        self.client.force_login(User.objects.create_user("ali@x.com", "ali", PASSWORD))
        self.assertRedirects(self.client.get(self.url), "/")


class LoginLogoutTests(TestCase):
    url = reverse("accounts:login")

    def setUp(self):
        self.user = User.objects.create_user("ali@x.com", "ali", PASSWORD)

    def login(self, email="ali@x.com", password=PASSWORD, **extra):
        return self.client.post(self.url, {"username": email, "password": password, **extra})

    def test_login_with_email_in_any_case(self):
        response = self.login("Ali@X.com")
        self.assertRedirects(response, "/")
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_single_error_message(self):
        for email, password in [("ali@x.com", "yanlis"), ("yok@x.com", PASSWORD)]:
            with self.subTest(email=email):
                response = self.login(email, password)
                self.assertEqual(response.context["form"].non_field_errors(), [LOGIN_ERROR])
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_inactive_user_gets_same_message(self):
        self.user.is_active = False
        self.user.save()
        self.assertContains(self.login(), LOGIN_ERROR)

    def test_safe_next_is_followed_and_kept_in_links(self):
        response = self.client.get(self.url + "?next=/anket/yeni/")
        self.assertContains(response, "/kayit/?next=/anket/yeni/")
        response = self.login(next="/anket/yeni/")
        self.assertRedirects(response, "/anket/yeni/", fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        for bad in ["https://kotu.example/", "//kotu.example/", "javascript:alert(1)"]:
            with self.subTest(next=bad):
                self.client.logout()
                self.assertRedirects(self.login(next=bad), "/")

    def test_member_is_redirected_home(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(self.url + "?next=/giris/"), "/")

    def test_logout_only_with_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), "/")
        self.assertNotIn("_auth_user_id", self.client.session)


class HeaderTests(TestCase):
    def test_guest_menu(self):
        response = self.client.get("/")
        self.assertContains(response, "Giriş yap")
        self.assertContains(response, "Kayıt ol")
        self.assertNotContains(response, "Çıkış yap")

    def test_member_menu_shows_username_not_email(self):
        self.client.force_login(User.objects.create_user("gizli@x.com", "ali_42", PASSWORD))
        response = self.client.get("/")
        self.assertContains(response, "ali_42")
        self.assertContains(response, "Çıkış yap")
        self.assertNotContains(response, "Giriş yap")
        self.assertNotContains(response, "gizli@x.com")
