from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm

from .fields import LowercaseEmailFormField
from .models import User

LOGIN_ERROR = "E-posta veya parola hatalı."


class RegisterForm(BaseUserCreationForm):
    class Meta:
        model = User
        fields = ("email", "username")
        # Küçük harfe çeviren form alanları modelden gelsin.
        field_classes = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs["autocomplete"] = "email"
        self.fields["username"].widget.attrs.update(autocomplete="username", autocapitalize="none")
        self.fields["username"].help_text = "3-20 karakter: a-z, 0-9 ve _"
        self.fields["password1"].help_text = "En az 8 karakter olsun, sadece rakam olmasın."
        self.fields["password2"].label = "Parola tekrarı"
        self.fields["password2"].help_text = ""


class LoginForm(AuthenticationForm):
    # Alanın adı "username" kalmalı, AuthenticationForm onu bekliyor.
    username = LowercaseEmailFormField(
        label="E-posta",
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}),
    )

    error_messages = {"invalid_login": LOGIN_ERROR, "inactive": LOGIN_ERROR}
