"""E-posta ve kullanıcı adını her yerde küçük harfle tutan alanlar."""

from django import forms
from django.db import models


class LowercaseFormMixin:
    def to_python(self, value):
        return super().to_python(value).lower()


class LowercaseCharFormField(LowercaseFormMixin, forms.CharField):
    pass


class LowercaseEmailFormField(LowercaseFormMixin, forms.EmailField):
    pass


class LowercaseModelMixin:
    """Değeri doğrulamada, kayıtta ve sorguda küçük harfe çevirir."""

    form_class = None

    def to_python(self, value):
        value = super().to_python(value)
        return value.lower() if value else value

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return value.lower() if value else value

    def pre_save(self, model_instance, add):
        value = self.to_python(getattr(model_instance, self.attname))
        setattr(model_instance, self.attname, value)
        return value

    def formfield(self, **kwargs):
        return super().formfield(**{"form_class": self.form_class, **kwargs})


class LowercaseCharField(LowercaseModelMixin, models.CharField):
    form_class = LowercaseCharFormField


class LowercaseEmailField(LowercaseModelMixin, models.EmailField):
    form_class = LowercaseEmailFormField

    def formfield(self, **kwargs):
        # EmailField kendi form_class değerini verdiği için burada ezmek gerekiyor.
        return super().formfield(**{**kwargs, "form_class": self.form_class})
