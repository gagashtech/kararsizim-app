import uuid
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, OuterRef, Prefetch, Subquery
from django.db.models.functions import Coalesce
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView

from .bots import ensure_activity
from .forms import OPTION_MAX_LENGTH, CommentForm, PollForm
from .models import Comment, Option, Poll, open_filter
from .voting import cast_vote, prepare_polls, read_guest_token, set_guest_cookie

ALREADY_VOTED = "Bu ankete zaten oy verdin."
CLOSED = "Bu anketin süresi doldu."
TOO_FAST = "Çok hızlı gidiyorsun. Biraz bekleyip tekrar dene."
POLLS_PER_HOUR = 10
COMMENTS_PER_MINUTE = 5


def polls_for_display():
    # Sorgu sayısı anket sayısıyla artmasın.
    # Gruplu sorguda Meta.ordering uygulanmadığı için sıra açıkça verilir.
    options = Option.objects.annotate(vote_count=Count("votes")).order_by("position")
    comments = Comment.objects.filter(poll=OuterRef("pk")).order_by().values("poll").annotate(total=Count("pk"))
    return (
        Poll.objects.select_related("owner")
        .annotate(comment_count=Coalesce(Subquery(comments.values("total")), 0))
        .prefetch_related(Prefetch("options", queryset=options))
    )


class FeedView(ListView):
    template_name = "polls/home.html"
    context_object_name = "polls"
    paginate_by = 20
    tab = "new"  # "new", "popular" veya "closed"

    def get_queryset(self):
        ensure_activity()
        # Gruplu sorguda Meta.ordering uygulanmadığı için sıra açıkça verilir.
        polls = polls_for_display().order_by("-created_at", "-id")
        if self.tab == "closed":
            return polls.exclude(open_filter())
        polls = polls.filter(open_filter())
        if self.tab == "popular":
            polls = polls.annotate(popularity=Count("votes")).order_by("-popularity", "-created_at", "-id")
        return polls

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        prepare_polls(context["polls"], self.request.user, read_guest_token(self.request))
        context["tab"] = self.tab
        if not context["polls"]:
            context["no_polls_at_all"] = not Poll.objects.exists()
        return context


class PollDetailView(DetailView):
    template_name = "polls/detail.html"
    context_object_name = "poll"

    def get_queryset(self):
        return polls_for_display()

    def get_object(self, queryset=None):
        ensure_activity()
        poll = super().get_object(queryset)
        prepare_polls([poll], self.request.user, read_guest_token(self.request))
        return poll

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        comments = list(self.object.comments.select_related("user"))
        for comment in comments:
            comment.thread = [c for c in comments if c.parent_id == comment.pk]
        context["comments"] = [c for c in comments if c.parent_id is None]
        context["comment_form"] = CommentForm()
        return context


@require_POST
@login_required
def add_comment(request, pk):
    poll = get_object_or_404(Poll, pk=pk)
    form = CommentForm(request.POST)
    parent = None
    if parent_id := request.POST.get("parent", ""):
        if not parent_id.isdecimal():
            return HttpResponseBadRequest("Geçersiz yorum.")
        parent = get_object_or_404(poll.comments, pk=parent_id)
    recent = Comment.objects.filter(user=request.user, created_at__gt=timezone.now() - timedelta(minutes=1))
    if recent.count() >= COMMENTS_PER_MINUTE:
        messages.info(request, TOO_FAST)
    elif form.is_valid():
        comment = form.save(commit=False)
        comment.poll, comment.user = poll, request.user
        if parent:
            comment.parent_id = parent.parent_id or parent.pk
        comment.save()
    else:
        messages.info(request, "Yorum boş olamaz ve en fazla 300 karakter olabilir.")
    return redirect(poll.get_absolute_url() + "#yorumlar")


@require_POST
@login_required
def delete_comment(request, pk):
    comment = get_object_or_404(Comment, pk=pk, user=request.user)
    poll = comment.poll
    comment.delete()
    return redirect(poll.get_absolute_url() + "#yorumlar")


@require_POST
def vote(request, pk):
    poll = get_object_or_404(Poll, pk=pk)
    wants_json = "application/json" in request.headers.get("Accept", "")
    try:
        option = poll.options.get(pk=int(request.POST.get("option", "")))
    except (ValueError, OverflowError, Option.DoesNotExist):
        message = "Geçersiz seçenek."
        if wants_json:
            return JsonResponse({"message": message}, status=400)
        return HttpResponseBadRequest(message)

    is_open = poll.is_open
    user, token, new_token = None, None, False
    if request.user.is_authenticated:
        user = request.user
    else:
        token = read_guest_token(request)
        if token is None and is_open:
            token, new_token = uuid.uuid4(), True
    if not is_open:
        message = CLOSED
    else:
        message = "" if cast_vote(option, user=user, guest_token=token) else ALREADY_VOTED

    if wants_json:
        response = results_response(request, pk, token, message)
    else:
        if message:
            messages.info(request, message)
        target = request.POST.get("next", "")
        if not url_has_allowed_host_and_scheme(
            target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            target = poll.get_absolute_url()
        response = redirect(target)
    if new_token:
        set_guest_cookie(response, token)
    return response


def results_response(request, pk, guest_token, message):
    poll = polls_for_display().get(pk=pk)
    prepare_polls([poll], request.user, guest_token)
    data = {"message": message, "closed": not poll.is_open}
    if poll.show_results:
        data.update(
            total=poll.total_votes,
            chosen=poll.my_option_id,
            options=[
                {"id": o.pk, "votes": o.votes_shown, "percent": o.percent} for o in poll.options.all()
            ],
        )
    return JsonResponse(data)


@login_required
def create_poll(request):
    form = PollForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        hour_ago = timezone.now() - timedelta(hours=1)
        if Poll.objects.filter(owner=request.user, created_at__gt=hour_ago).count() >= POLLS_PER_HOUR:
            form.add_error(None, TOO_FAST)
    if form.is_valid():
        with transaction.atomic():
            poll = form.save(commit=False)
            poll.owner = request.user
            poll.save()
            Option.objects.bulk_create(
                Option(poll=poll, text=text, position=position)
                for position, text in enumerate(form.cleaned_data["options"], start=1)
            )
        return redirect(poll)
    return render(request, "polls/create.html", {"form": form, "option_max_length": OPTION_MAX_LENGTH})


@login_required
def delete_poll(request, pk):
    # Başkasının anketi "yok" gibi davranır.
    poll = get_object_or_404(Poll, pk=pk, owner=request.user)
    if request.method == "POST":
        poll.delete()
        return redirect("polls:home")
    return render(request, "polls/delete.html", {"poll": poll})
