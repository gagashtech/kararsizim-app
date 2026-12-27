import uuid

from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from .models import Vote
from .tests import PASSWORD, make_poll, make_user
from .views import ALREADY_VOTED
from .voting import GUEST_COOKIE

JSON = {"Accept": "application/json"}


class VotingTestCase(TestCase):
    def setUp(self):
        self.owner = make_user("sahip")
        self.poll = make_poll(self.owner)
        self.first, self.second = self.poll.options.all()
        self.url = reverse("polls:vote", args=[self.poll.pk])

    def vote(self, option=None, client=None, **kwargs):
        option = option or self.first
        return (client or self.client).post(self.url, {"option": option.pk}, **kwargs)

    def pages(self):
        return ["/", self.poll.get_absolute_url()]

    def assert_results_hidden(self):
        for url in self.pages():
            with self.subTest(url=url):
                response = self.client.get(url)
                for marker in ("option-result", "option-fill", "Toplam", "has-results"):
                    self.assertNotContains(response, marker)
                poll = response.context["poll"] if url != "/" else response.context["polls"][0]
                self.assertFalse(hasattr(poll, "total_votes"))


class MemberVoteTests(VotingTestCase):
    def setUp(self):
        super().setUp()
        self.member = make_user("uye")
        self.client.force_login(self.member)

    def test_vote_is_stored_on_user(self):
        response = self.vote()
        self.assertRedirects(response, self.poll.get_absolute_url())
        vote = Vote.objects.get()
        self.assertEqual((vote.user, vote.guest_token, vote.option), (self.member, None, self.first))
        self.assertNotIn(GUEST_COOKIE, response.cookies)

    def test_second_vote_is_rejected(self):
        self.vote()
        response = self.vote(self.second, follow=True)
        self.assertContains(response, ALREADY_VOTED)
        self.assertContains(response, "%100 · 1 oy")
        self.assertEqual(Vote.objects.get().option, self.first)

    def test_results_appear_after_voting(self):
        self.assert_results_hidden()
        self.vote()
        for url in self.pages():
            response = self.client.get(url)
            self.assertContains(response, "%100 · 1 oy")
            self.assertContains(response, "%0 · 0 oy")
            self.assertContains(response, "Toplam 1 oy")
            self.assertContains(response, "Senin seçimin", count=1)
            self.assertNotContains(response, "vote-form")

    def test_owner_sees_results_without_voting_and_can_vote(self):
        self.client.force_login(self.owner)
        for url in self.pages():
            response = self.client.get(url)
            self.assertContains(response, "%0 · 0 oy", count=2)
            self.assertContains(response, "Toplam 0 oy")
            self.assertContains(response, "vote-form")
        self.vote()
        self.assertEqual(Vote.objects.get().user, self.owner)


class GuestVoteTests(VotingTestCase):
    def test_cookie_is_signed_and_protected(self):
        cookie = self.vote().cookies[GUEST_COOKIE]
        token = Vote.objects.get().guest_token
        self.assertTrue(cookie.value.startswith(f"{token}:"))
        self.assertEqual(cookie["max-age"], 60 * 60 * 24 * 365)
        self.assertEqual((cookie["httponly"], cookie["samesite"], cookie["secure"]), (True, "Lax", True))
        with self.settings(DEBUG=True):
            self.assertFalse(Client().post(self.url, {"option": self.first.pk}).cookies[GUEST_COOKIE]["secure"])

    def test_second_vote_is_rejected(self):
        self.vote()
        response = self.vote(self.second, follow=True)
        self.assertContains(response, ALREADY_VOTED)
        self.assertEqual(Vote.objects.count(), 1)

    def test_broken_cookie_gets_new_token(self):
        for value in ("bozuk", f"{uuid.uuid4()}:sahte:imza"):
            with self.subTest(value=value):
                self.client.cookies[GUEST_COOKIE] = value
                self.assertEqual(self.client.get("/").status_code, 200)
                response = self.vote()
                self.assertEqual(response.status_code, 302)
                self.assertIn(GUEST_COOKIE, response.cookies)
        self.assertEqual(Vote.objects.count(), 2)

    def test_results_hidden_until_vote(self):
        self.vote(client=Client())  # başkasının oyu
        self.assert_results_hidden()
        self.vote(self.second)
        response = self.client.get("/")
        self.assertContains(response, "%50 · 1 oy", count=2)

    def test_percent_with_three_votes(self):
        for option in (self.first, self.first, self.second):
            self.vote(option, client=Client())
        self.client.force_login(self.owner)
        response = self.client.get("/")
        self.assertContains(response, "%67 · 2 oy")
        self.assertContains(response, "%33 · 1 oy")


class VoteRequestTests(VotingTestCase):
    def test_option_of_another_poll_is_rejected(self):
        other = make_poll(self.owner, "Başka soru?").options.first()
        for value in (other.pk, "abc", "", "9" * 30):
            for headers in ({}, JSON):
                with self.subTest(value=value, headers=headers):
                    response = self.client.post(self.url, {"option": value}, headers=headers)
                    self.assertEqual(response.status_code, 400)
                    self.assertNotIn(GUEST_COOKIE, response.cookies)
        self.assertFalse(Vote.objects.exists())

    def test_only_post_and_csrf_protected(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.vote(client=Client(enforce_csrf_checks=True)).status_code, 403)
        missing = reverse("polls:vote", args=[999])
        self.assertEqual(self.client.post(missing, {"option": self.first.pk}).status_code, 404)

    def test_plain_form_redirects_back(self):
        back = f"/?page=1#anket-{self.poll.pk}"
        self.assertContains(self.client.get("/?page=1"), f'name="next" value="{back}"')
        response = self.client.post(self.url, {"option": self.first.pk, "next": back})
        self.assertRedirects(response, back, fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        for bad in ("https://kotu.example/", "//kotu.example/", "javascript:alert(1)"):
            response = Client().post(self.url, {"option": self.first.pk, "next": bad})
            self.assertRedirects(response, self.poll.get_absolute_url(), fetch_redirect_response=False)

    def test_json_vote_and_repeat(self):
        response = self.vote(headers=JSON)
        expected = {
            "message": "",
            "closed": False,
            "total": 1,
            "chosen": self.first.pk,
            "options": [
                {"id": self.first.pk, "votes": 1, "percent": 100},
                {"id": self.second.pk, "votes": 0, "percent": 0},
            ],
        }
        self.assertEqual(response.json(), expected)
        self.assertIn(GUEST_COOKIE, response.cookies)
        self.assertEqual(self.vote(self.second, headers=JSON).json(), {**expected, "message": ALREADY_VOTED})

    def test_database_constraints(self):
        member, token = make_user("uye"), uuid.uuid4()
        base = {"poll": self.poll, "option": self.first}
        Vote.objects.create(**base, user=member)
        Vote.objects.create(**base, guest_token=token)
        for bad in ({}, {"user": self.owner, "guest_token": uuid.uuid4()}, {"user": member}, {"guest_token": token}):
            with self.subTest(bad=bad), self.assertRaises(IntegrityError), transaction.atomic():
                Vote.objects.create(**base, **bad)


class TransferTests(VotingTestCase):
    def setUp(self):
        super().setUp()
        self.other_poll = make_poll(self.owner, "İkinci soru?")
        self.member = make_user("uye")

    def guest_votes(self):
        self.vote(self.second)
        option = self.other_poll.options.first()
        self.client.post(reverse("polls:vote", args=[self.other_poll.pk]), {"option": option.pk})

    def assert_transferred(self, user):
        self.assertEqual(Vote.objects.filter(user=user, guest_token=None).count(), 2)
        self.assertEqual(Vote.objects.count(), 2)

    def test_login_moves_votes(self):
        self.guest_votes()
        self.client.post(reverse("accounts:login"), {"username": self.member.email, "password": PASSWORD})
        self.assert_transferred(self.member)

    def test_register_moves_votes(self):
        self.guest_votes()
        self.client.post(reverse("accounts:register"), {
            "email": "yeni@x.com", "username": "yeni", "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assert_transferred(Vote.objects.first().user)
        self.assertEqual(Vote.objects.first().user.username, "yeni")

    def test_existing_account_vote_wins_without_double_count(self):
        Vote.objects.create(poll=self.poll, option=self.first, user=self.member)
        self.guest_votes()
        self.assertEqual(Vote.objects.count(), 3)
        self.client.post(reverse("accounts:login"), {"username": self.member.email, "password": PASSWORD})
        self.assert_transferred(self.member)
        self.assertEqual(Vote.objects.get(poll=self.poll).option, self.first)


class VotingQueryTests(VotingTestCase):
    def test_guest_query_count_does_not_grow(self):
        self.vote()
        # Sayım, anketler, seçenekler (oy sayılarıyla), kendi oyları.
        with self.assertNumQueries(4):
            self.client.get("/")
        for i in range(8):
            poll = make_poll(self.owner, f"Soru {i} burada")
            self.client.post(reverse("polls:vote", args=[poll.pk]), {"option": poll.options.first().pk})
        with self.assertNumQueries(4):
            self.client.get("/")
