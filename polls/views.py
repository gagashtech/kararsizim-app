import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Prefetch
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView

from .forms import OPTION_MAX_LENGTH, PollForm
from .models import POLL_LIFETIME, Option, Poll
from .voting import cast_vote, prepare_polls, read_guest_token, set_guest_cookie

ALREADY_VOTED = "Bu ankete zaten oy verdin."
CLOSED = "Bu anketin süresi doldu."


def polls_for_display():
    # Sorgu sayısı anket sayısıyla artmasın.
    # Gruplu sorguda Meta.ordering uygulanmadığı için sıra açıkça verilir.
    options = Option.objects.annotate(vote_count=Count("votes")).order_by("position")
    return Poll.objects.select_related("owner").prefetch_related(Prefetch("options", queryset=options))


class FeedView(ListView):
    template_name = "polls/home.html"
    context_object_name = "polls"
    paginate_by = 20
    tab = "new"  # "new", "popular" veya "closed"

    def get_queryset(self):
        polls = polls_for_display()
        cutoff = timezone.now() - POLL_LIFETIME
        if self.tab == "closed":
            return polls.filter(created_at__lte=cutoff)
        polls = polls.filter(created_at__gt=cutoff)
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
        poll = super().get_object(queryset)
        prepare_polls([poll], self.request.user, read_guest_token(self.request))
        return poll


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
