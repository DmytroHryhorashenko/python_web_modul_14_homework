from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Author, Quote, Tag


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")


class AuthorForm(forms.ModelForm):
    class Meta:
        model = Author
        fields = ("fullname", "born_date", "born_location", "description")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
        }


class QuoteForm(forms.ModelForm):
    tags = forms.CharField(
        label="Tags",
        help_text="Comma-separated tags, e.g. life, inspirational",
        widget=forms.TextInput(attrs={"placeholder": "life, inspirational"}),
    )

    class Meta:
        model = Quote
        fields = ("text", "author", "tags")
        widgets = {
            "text": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["tags"].initial = ", ".join(
                t.name for t in self.instance.tags.all()
            )

    def clean_tags(self):
        raw = self.cleaned_data.get("tags", "")
        names = [part.strip() for part in raw.split(",") if part.strip()]
        return names

    def save(self, commit=True):
        quote = super().save(commit=commit)
        tag_names = self.cleaned_data.get("tags", [])
        tag_objects = []
        for name in tag_names:
            tag, _ = Tag.objects.get_or_create(name=name)
            tag_objects.append(tag)
        quote.tags.set(tag_objects)
        return quote
