import unicodedata

from django import forms

from .models import DEFAULT_DURATION, DURATIONS, MAX_OPTIONS, MIN_OPTIONS, Comment, Option, Poll

OPTION_MAX_LENGTH = Option._meta.get_field("text").max_length


def has_duplicates(texts):
    """Büyük/küçük harf farkını saymadan karşılaştırır (İ/i ve I/ı dahil)."""
    texts = [unicodedata.normalize("NFC", text) for text in texts]
    default = {text.casefold() for text in texts}
    turkish = {text.replace("İ", "i").replace("I", "ı").casefold() for text in texts}
    return min(len(default), len(turkish)) < len(texts)


class OptionListWidget(forms.Widget):
    def value_from_datadict(self, data, files, name):
        return data.getlist(name)


class OptionListField(forms.Field):
    """Aynı adlı birden fazla metin kutusu; boş kalanlar yok sayılır."""

    widget = OptionListWidget

    def clean(self, value):
        texts = [text.strip() for text in value or [] if text.strip()]
        if len(texts) < MIN_OPTIONS:
            raise forms.ValidationError(f"En az {MIN_OPTIONS} seçenek yaz.")
        if len(texts) > MAX_OPTIONS:
            raise forms.ValidationError(f"En fazla {MAX_OPTIONS} seçenek ekleyebilirsin.")
        if any(len(text) > OPTION_MAX_LENGTH for text in texts):
            raise forms.ValidationError(f"Her seçenek en fazla {OPTION_MAX_LENGTH} karakter olabilir.")
        if has_duplicates(texts):
            raise forms.ValidationError("Aynı seçeneği iki kez yazma.")
        return texts


class PollForm(forms.ModelForm):
    options = OptionListField(label="Seçenekler")
    duration_minutes = forms.TypedChoiceField(
        label="Anket ne kadar açık kalsın?",
        choices=DURATIONS,
        coerce=int,
        initial=DEFAULT_DURATION,
        required=False,
        empty_value=DEFAULT_DURATION,
    )

    class Meta:
        model = Poll
        fields = ("question", "duration_minutes")
        labels = {"question": "Neye karar veremiyorsun?"}

    def option_values(self):
        """Şablon için: yazılanlar korunur, en az MAX_OPTIONS kutu olur."""
        values = list(self["options"].value() or [])
        return values + [""] * (MAX_OPTIONS - len(values))


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("text",)
        labels = {"text": "Yorumun"}
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}
