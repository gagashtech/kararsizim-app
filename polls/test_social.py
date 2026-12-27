from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.backends import MAX_FAILURES
from accounts.models import LoginFailure, User

from .bots import BOT_NAMES, TARGET_OPEN_POLLS, TOPICS, ensure_activity
from .models import Comment, Poll, Vote, open_filter
from .tests import CREATE_URL, PASSWORD, make_poll, make_user
from .views import COMMENTS_PER_MINUTE, POLLS_PER_HOUR, TOO_FAST


class CommentTests(TestCase):
    def setUp(self):
        self.user = make_user("ali")
        self.poll = make_poll(self.user)
        self.url = reverse("polls:comment", args=[self.poll.pk])

    def test_member_comments_and_everyone_reads(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {"text": "  Bence sinema <b>"})
        self.assertRedirects(response, self.poll.get_absolute_url() + "#yorumlar", fetch_redirect_response=False)
        self.client.logout()
        page = self.client.get(self.poll.get_absolute_url())
        self.assertContains(page, "Bence sinema &lt;b&gt;")
        self.assertContains(page, "Yorum yazmak için giriş yap")
        self.assertNotContains(page, "gizli.example")
        self.assertContains(self.client.get("/"), "Yorumlar (1)")

    def test_guest_cannot_comment(self):
        self.assertEqual(self.client.post(self.url, {"text": "selam"}).status_code, 302)
        self.assertFalse(Comment.objects.exists())

    def test_reply_stays_under_the_main_comment(self):
        self.client.force_login(self.user)
        main = Comment.objects.create(poll=self.poll, user=self.user, text="ana")
        self.client.post(self.url, {"text": "cevap", "parent": main.pk})
        reply = Comment.objects.get(text="cevap")
        self.client.post(self.url, {"text": "cevaba cevap", "parent": reply.pk})
        self.assertEqual(main.replies.count(), 2)
        self.assertContains(self.client.get(self.poll.get_absolute_url()), "cevaba cevap")

    def test_cannot_reply_to_another_polls_comment(self):
        self.client.force_login(self.user)
        other = Comment.objects.create(poll=make_poll(self.user), user=self.user, text="başka")
        self.assertEqual(self.client.post(self.url, {"text": "x", "parent": other.pk}).status_code, 404)
        self.assertEqual(self.client.post(self.url, {"text": "x", "parent": "abc"}).status_code, 400)

    def test_empty_long_and_too_fast_are_rejected(self):
        self.client.force_login(self.user)
        for text in ("", "   ", "a" * 301):
            self.client.post(self.url, {"text": text})
        self.assertFalse(Comment.objects.exists())
        for i in range(COMMENTS_PER_MINUTE):
            self.client.post(self.url, {"text": f"yorum {i}"})
        self.assertContains(self.client.post(self.url, {"text": "bir daha"}, follow=True), TOO_FAST)
        self.assertEqual(Comment.objects.count(), COMMENTS_PER_MINUTE)

    def test_only_owner_deletes(self):
        comment = Comment.objects.create(poll=self.poll, user=self.user, text="benim")
        url = reverse("polls:delete_comment", args=[comment.pk])
        self.client.force_login(make_user("veli"))
        self.assertEqual(self.client.post(url).status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.assertFalse(Comment.objects.exists())


class DurationTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def create(self, **extra):
        return self.client.post(CREATE_URL, {"question": "Ne yapsam bugün?", "options": ["a", "b"], **extra})

    def test_chosen_duration_and_default(self):
        self.create(duration_minutes="15")
        self.create()
        self.assertEqual([p.duration_minutes for p in Poll.objects.order_by("id")], [15, 60])
        self.create(duration_minutes="7")
        self.assertEqual(Poll.objects.count(), 2)

    def test_each_duration_closes_on_time(self):
        for minutes in (15, 60, 1440):
            poll = make_poll(self.user)
            for age, is_open in ((minutes - 1, True), (minutes + 1, False)):
                with self.subTest(minutes=minutes, age=age):
                    Poll.objects.filter(pk=poll.pk).update(
                        duration_minutes=minutes, created_at=timezone.now() - timedelta(minutes=age)
                    )
                    self.assertEqual(Poll.objects.filter(open_filter(), pk=poll.pk).exists(), is_open)
                    self.assertEqual(Poll.objects.get(pk=poll.pk).is_open, is_open)

    def test_hourly_poll_limit(self):
        for _ in range(POLLS_PER_HOUR):
            self.create()
        self.assertContains(self.create(), TOO_FAST)
        self.assertEqual(Poll.objects.count(), POLLS_PER_HOUR)


class LoginThrottleTests(TestCase):
    def login(self, password, url="accounts:login"):
        return self.client.post(reverse(url), {"username": "ALI@gizli.example", "password": password})

    def test_blocks_after_too_many_failures(self):
        make_user("ali")
        for _ in range(MAX_FAILURES):
            self.login("yanlis")
        self.assertContains(self.login(PASSWORD), "E-posta veya parola hatalı.")
        self.assertNotIn("_auth_user_id", self.client.session)
        LoginFailure.objects.update(created_at=timezone.now() - timedelta(minutes=16))
        self.assertEqual(self.login(PASSWORD).status_code, 302)
        self.assertFalse(LoginFailure.objects.exists())

    def test_admin_login_is_throttled_too(self):
        User.objects.create_superuser("ali@gizli.example", "ali", PASSWORD)
        for _ in range(MAX_FAILURES):
            self.login("yanlis", "admin:login")
        self.login(PASSWORD, "admin:login")
        self.assertNotIn("_auth_user_id", self.client.session)


class BotTests(TestCase):
    def test_disabled_by_default(self):
        self.client.get("/")
        self.assertFalse(Poll.objects.exists())

    @override_settings(BOTS_ENABLED=True)
    def test_fills_feed_with_labelled_bots(self):
        response = self.client.get("/")
        self.assertEqual(Poll.objects.filter(open_filter()).count(), TARGET_OPEN_POLLS)
        self.assertContains(response, 'class="bot-tag"')
        self.assertNotContains(response, "bot.invalid")
        ensure_activity()
        self.assertEqual(Poll.objects.count(), TARGET_OPEN_POLLS)
        self.assertEqual(len({p.question for p in Poll.objects.all()}), TARGET_OPEN_POLLS)
        for bot in User.objects.filter(is_bot=True):
            self.assertFalse(bot.has_usable_password())

    @override_settings(BOTS_ENABLED=True)
    def test_real_members_are_left_alone(self):
        real = make_user(BOT_NAMES[0])
        mine = make_poll(real)
        ensure_activity()
        self.assertFalse(mine.votes.exists())
        self.assertFalse(Poll.objects.filter(owner=real).exclude(pk=mine.pk).exists())
        self.assertFalse(Vote.objects.filter(user=real).exists())
        self.assertFalse(Comment.objects.filter(user=real).exists())

    @override_settings(BOTS_ENABLED=True)
    def test_old_bot_polls_are_removed_unless_someone_joined(self):
        ensure_activity()
        joined, *others = Poll.objects.all()
        Comment.objects.create(poll=joined, user=make_user("veli"), text="ben de")
        Poll.objects.update(created_at=timezone.now() - timedelta(days=3))
        ensure_activity()
        self.assertTrue(Poll.objects.filter(pk=joined.pk).exists())
        self.assertFalse(Poll.objects.filter(pk__in=[p.pk for p in others]).exists())

    @override_settings(BOTS_ENABLED=True)
    def test_bots_answer_member_comment_once_and_after_a_delay(self):
        ensure_activity()
        poll = Poll.objects.first()
        mine = Comment.objects.create(poll=poll, user=make_user("veli"), text="bence ilki")
        ensure_activity()
        self.assertFalse(mine.replies.exists())
        Comment.objects.filter(pk=mine.pk).update(created_at=timezone.now() - timedelta(minutes=10))
        ensure_activity()
        ensure_activity()
        self.assertEqual(mine.replies.filter(user__is_bot=True).count(), 1)

    @override_settings(BOTS_ENABLED=True)
    def test_activity_grows_with_time_and_is_not_repeated(self):
        ensure_activity()
        Poll.objects.update(duration_minutes=1440, created_at=timezone.now() - timedelta(hours=3))
        ensure_activity()
        counts = Vote.objects.count(), Comment.objects.count()
        ensure_activity()
        self.assertEqual((Vote.objects.count(), Comment.objects.count()), counts)
        self.assertTrue(Comment.objects.filter(parent__isnull=False).exists())

    def test_topics_fit_the_models(self):
        for question, options, comments, _ in TOPICS:
            with self.subTest(question=question):
                self.assertTrue(5 <= len(question) <= 160)
                self.assertTrue(2 <= len(options) <= 5 and all(len(o) <= 60 for o in options))
                self.assertTrue(all(len(c) <= 300 for c in comments))
