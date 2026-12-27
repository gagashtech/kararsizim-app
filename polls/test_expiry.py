from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from .models import Poll, Vote
from .test_voting import JSON, VotingTestCase
from .tests import make_poll
from .views import CLOSED
from .voting import GUEST_COOKIE


def age(poll, minutes):
    Poll.objects.filter(pk=poll.pk).update(created_at=timezone.now() - timedelta(minutes=minutes))


class ExpiryTests(VotingTestCase):
    def test_open_poll_shows_time_left(self):
        age(self.poll, 28)
        self.assertContains(self.client.get("/"), "32 dk kaldı")
        age(self.poll, 59)
        self.assertEqual(self.vote().status_code, 302)
        self.assertEqual(Vote.objects.count(), 1)

    def test_closed_poll_rejects_votes(self):
        age(self.poll, 60)
        response = self.vote(follow=True)
        self.assertContains(response, CLOSED)
        self.assertNotIn(GUEST_COOKIE, self.client.cookies)
        data = self.vote(headers=JSON).json()
        self.assertEqual((data["message"], data["closed"], data["total"]), (CLOSED, True, 0))
        self.client.force_login(self.owner)
        self.vote()
        self.assertFalse(Vote.objects.exists())

    def test_closed_poll_results_are_public(self):
        self.vote()
        self.client.cookies.clear()
        age(self.poll, 61)
        for url in (reverse("polls:closed"), self.poll.get_absolute_url()):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "%100 · 1 oy")
                self.assertContains(response, "Süresi doldu")
                self.assertNotContains(response, "vote-form")


class TabTests(VotingTestCase):
    def questions(self, name):
        return [poll.question for poll in self.client.get(reverse(name)).context["polls"]]

    def test_open_and_closed_polls_are_separated(self):
        old = make_poll(self.owner, "Eski soru?")
        age(old, 90)
        for name in ("polls:home", "polls:popular"):
            self.assertEqual(self.questions(name), [self.poll.question])
        self.assertEqual(self.questions("polls:closed"), ["Eski soru?"])

    def test_popular_orders_by_votes_without_showing_counts(self):
        make_poll(self.owner, "Daha yeni soru?")
        self.vote()
        self.client.cookies.clear()
        self.assertEqual(self.questions("polls:home"), ["Daha yeni soru?", self.poll.question])
        self.assertEqual(self.questions("polls:popular"), [self.poll.question, "Daha yeni soru?"])
        response = self.client.get(reverse("polls:popular"))
        for marker in ("option-result", "Toplam"):
            self.assertNotContains(response, marker)

    def test_empty_messages(self):
        self.assertContains(self.client.get(reverse("polls:closed")), "Henüz kapanan anket yok.")
        age(self.poll, 90)
        self.assertContains(self.client.get("/"), "Şu an açık anket yok.")
        self.assertContains(self.client.get(reverse("polls:popular")), "Şu an açık anket yok.")

    def test_current_tab_is_marked(self):
        for name in ("polls:home", "polls:popular", "polls:closed"):
            self.assertContains(
                self.client.get(reverse(name)), f'href="{reverse(name)}" aria-current="page"'
            )
