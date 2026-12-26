from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.generic import DetailView, ListView

from .forms import OPTION_MAX_LENGTH, PollForm
from .models import Option, Poll


def polls_for_display():
    # Sorgu sayısı anket sayısıyla artmasın.
    return Poll.objects.select_related("owner").prefetch_related("options")


class FeedView(ListView):
    template_name = "polls/home.html"
    context_object_name = "polls"
    paginate_by = 20

    def get_queryset(self):
        return polls_for_display()


class PollDetailView(DetailView):
    template_name = "polls/detail.html"
    context_object_name = "poll"

    def get_queryset(self):
        return polls_for_display()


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
