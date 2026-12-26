from unittest import mock

from django.db import IntegrityError
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views.defaults import server_error

from accounts.models import User

from .models import Option, Poll

PASSWORD = "deneme-Parola-42"
CREATE_URL = reverse("polls:create")


def make_user(username="ali"):
    return User.objects.create_user(f"{username}@gizli.example", username, PASSWORD)


def make_poll(owner, question="Sinema mı, restoran mı?", options=("Sinema", "Restoran")):
    poll = Poll.objects.create(owner=owner, question=question)
    Option.objects.bulk_create(Option(poll=poll, text=t, position=i) for i, t in enumerate(options, 1))
    return poll


class CreatePollTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def post(self, options, question="Akşam ne yapsam?"):
        return self.client.post(CREATE_URL, {"question": question, "options": options})

    def assert_rejected(self, response, field="options"):
        self.assertEqual(response.status_code, 200)
        self.assertIn(field, response.context["form"].errors)
        self.assertFalse(Poll.objects.exists())
        self.assertFalse(Option.objects.exists())

    def test_two_and_five_options_are_accepted(self):
        for count in (2, 5):
            with self.subTest(count=count):
                response = self.post([f"Seçenek {i}" for i in range(count)])
                poll = Poll.objects.first()
                self.assertRedirects(response, poll.get_absolute_url())
                self.assertEqual(poll.owner, self.user)
                self.assertEqual([o.position for o in poll.options.all()], list(range(1, count + 1)))

    def test_one_or_six_options_are_rejected(self):
        for options in (["Tek"], [f"S{i}" for i in range(6)]):
            with self.subTest(count=len(options)):
                self.assert_rejected(self.post(options))

    def test_blank_options_are_ignored(self):
        self.assert_rejected(self.post(["Sinema", "   ", ""]))
        self.post(["", " Sinema ", "", "Restoran", ""])
        options = Poll.objects.get().options.all()
        self.assertEqual([(o.position, o.text) for o in options], [(1, "Sinema"), (2, "Restoran")])

    def test_same_options_are_rejected(self):
        for pair in (["Sinema", "  sinema "], ["İzmir", "izmir"], ["IRMAK", "ırmak"], ["IPHONE", "iphone"]):
            with self.subTest(pair=pair):
                self.assert_rejected(self.post(pair))

    def test_length_limits(self):
        self.assert_rejected(self.post(["a" * 61, "b"]))
        for question in ("", "  abcd  ", "a" * 161):
            with self.subTest(question=question):
                self.assert_rejected(self.post(["a", "b"], question), "question")

    def test_typed_texts_are_kept_on_error(self):
        response = self.post(["Sinema", "sinema", "", "Park"], "Ne yapsam bugün?")
        self.assertContains(response, 'value="Ne yapsam bugün?"')
        for value in ("Sinema", "sinema", "Park"):
            self.assertContains(response, f'value="{value}"')

    def test_form_has_five_option_inputs_without_javascript(self):
        self.assertContains(self.client.get(CREATE_URL), 'name="options"', count=5)

    def test_poll_and_options_are_saved_together(self):
        with mock.patch.object(Option.objects, "bulk_create", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                self.post(["a", "b"])
        self.assertFalse(Poll.objects.exists())

    def test_guest_cannot_create(self):
        self.client.logout()
        login_url = reverse("accounts:login") + "?next=" + CREATE_URL
        self.assertRedirects(self.client.get(CREATE_URL), login_url)
        self.assertRedirects(self.post(["a", "b"]), login_url)
        self.assertFalse(Poll.objects.exists())


class DeletePollTests(TestCase):
    def setUp(self):
        self.owner = make_user("ali")
        self.poll = make_poll(self.owner)
        self.url = reverse("polls:delete", args=[self.poll.pk])

    def test_owner_deletes_after_confirmation(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.url), "Evet, sil")
        self.assertTrue(Poll.objects.exists())
        self.assertRedirects(self.client.post(self.url), "/")
        self.assertFalse(Poll.objects.exists())
        self.assertFalse(Option.objects.exists())

    def test_others_cannot_delete(self):
        self.client.force_login(make_user("veli"))
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertNotContains(self.client.get("/"), self.url)
        self.assertTrue(Poll.objects.exists())

    def test_guest_cannot_delete(self):
        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("accounts:login") + "?next=" + self.url)
        self.assertTrue(Poll.objects.exists())

    def test_delete_link_is_shown_to_owner(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get("/"), self.url)
        self.assertContains(self.client.get(self.poll.get_absolute_url()), self.url)


class ListingTests(TestCase):
    def test_empty_state(self):
        response = self.client.get("/")
        self.assertContains(response, "Henüz anket yok. İlk soruyu sen sor.")
        self.assertContains(response, CREATE_URL)

    def test_newest_first_and_twenty_per_page(self):
        owner = make_user()
        for i in range(21):
            make_poll(owner, f"Soru numara {i}")
        first = self.client.get("/").context["polls"]
        self.assertEqual(len(first), 20)
        self.assertEqual(first[0].question, "Soru numara 20")
        second = self.client.get("/?page=2").context["polls"]
        self.assertEqual([p.question for p in second], ["Soru numara 0"])

    def test_detail_page(self):
        poll = make_poll(make_user())
        response = self.client.get(poll.get_absolute_url())
        for text in ("ali", "az önce", poll.question, "Sinema", "Restoran"):
            self.assertContains(response, text)
        self.assertEqual(self.client.get(reverse("polls:detail", args=[999])).status_code, 404)

    def test_query_count_does_not_grow_with_polls(self):
        owner = make_user()
        make_poll(owner)
        # Sayım, anketler (sahipleriyle), seçenekler.
        with self.assertNumQueries(3):
            self.client.get("/")
        for i in range(10):
            make_poll(make_user(f"uye_{i}"))
        with self.assertNumQueries(3):
            self.client.get("/")
        self.client.force_login(owner)
        # Ek olarak oturum, kullanıcı ve kendi oyları.
        with self.assertNumQueries(6):
            self.client.get("/")

    def test_email_is_never_shown(self):
        owner = make_user("ali")
        poll = make_poll(owner)
        public = ["/", poll.get_absolute_url(), reverse("accounts:login"), reverse("accounts:register")]
        private = ["/", poll.get_absolute_url(), CREATE_URL, reverse("polls:delete", args=[poll.pk])]
        for url in public:
            with self.subTest(url=url):
                self.assertNotContains(self.client.get(url), "gizli.example")
        for user in (owner, make_user("veli")):
            self.client.force_login(user)
            for url in private:
                with self.subTest(url=url, user=user.username):
                    self.assertNotIn(b"gizli.example", self.client.get(url).content)


class PollAdminTests(TestCase):
    def test_admin_pages_open(self):
        admin = User.objects.create_superuser("yonetici@x.com", "yonetici", PASSWORD)
        poll = make_poll(admin)
        self.client.force_login(admin)
        for url in (
            reverse("admin:polls_poll_changelist"),
            reverse("admin:polls_poll_add"),
            reverse("admin:polls_poll_change", args=[poll.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class ErrorPageTests(TestCase):
    def test_404_page(self):
        for url in ("/yok/", reverse("polls:detail", args=[999])):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Sayfayı bulamadık", status_code=404)
                self.assertContains(response, "favicon.svg", status_code=404)

    def test_500_page_renders_without_context(self):
        response = server_error(RequestFactory().get("/"))
        self.assertContains(response, "Bir şeyler ters gitti", status_code=500)
        self.assertContains(response, "/static/css/style.css", status_code=500)
