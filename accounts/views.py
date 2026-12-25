from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.views import RedirectURLMixin
from django.shortcuts import redirect, resolve_url
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import FormView

from .forms import LoginForm, RegisterForm


class GuestOnlyMixin:
    """Giriş yapmış kullanıcıyı ana sayfaya gönderir."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("polls:home")
        return super().dispatch(request, *args, **kwargs)


class LoginView(GuestOnlyMixin, DjangoLoginView):
    # "next" doğrulamasını (url_has_allowed_host_and_scheme) Django yapıyor.
    form_class = LoginForm
    template_name = "accounts/login.html"


@method_decorator([sensitive_post_parameters(), never_cache], name="dispatch")
class RegisterView(GuestOnlyMixin, RedirectURLMixin, FormView):
    form_class = RegisterForm
    template_name = "accounts/register.html"

    def get_default_redirect_url(self):
        return resolve_url(settings.LOGIN_REDIRECT_URL)

    def get_context_data(self, **kwargs):
        # RedirectURLMixin "next" değerini yalnızca güvenliyse döndürür.
        return super().get_context_data(next=self.get_redirect_url(), **kwargs)

    def form_valid(self, form):
        login(self.request, form.save())
        return super().form_valid(form)
