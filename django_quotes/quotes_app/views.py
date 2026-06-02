from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from .forms import AuthorForm, QuoteForm, RegisterForm
from .models import Author, Quote, Tag
from .services.scraper import QuotesScraper


def quote_list(request):
    quotes = Quote.objects.select_related("author").prefetch_related("tags")
    paginator = Paginator(quotes, settings.QUOTES_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "quotes_app/quote_list.html",
        {"page_obj": page_obj, "quotes": page_obj.object_list},
    )


def quote_by_tag(request, slug):
    tag = get_object_or_404(Tag, slug=slug)
    quotes = (
        Quote.objects.filter(tags=tag)
        .select_related("author")
        .prefetch_related("tags")
    )
    paginator = Paginator(quotes, settings.QUOTES_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "quotes_app/quote_by_tag.html",
        {"tag": tag, "page_obj": page_obj, "quotes": page_obj.object_list},
    )


def author_detail(request, slug):
    author = get_object_or_404(
        Author.objects.prefetch_related(
            Prefetch("quotes", queryset=Quote.objects.prefetch_related("tags"))
        ),
        slug=slug,
    )
    return render(request, "quotes_app/author_detail.html", {"author": author})


def author_list(request):
    authors = Author.objects.annotate(quote_count=Count("quotes")).order_by("fullname")
    return render(request, "quotes_app/author_list.html", {"authors": authors})


def register(request):
    if request.user.is_authenticated:
        return redirect("quote_list")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Реєстрацію успішно завершено.")
            return redirect("quote_list")
    else:
        form = RegisterForm()

    return render(request, "quotes_app/register.html", {"form": form})


class UserLoginView(LoginView):
    template_name = "quotes_app/login.html"
    redirect_authenticated_user = True


class UserLogoutView(LogoutView):
    next_page = reverse_lazy("quote_list")


@login_required
def author_add(request):
    if request.method == "POST":
        form = AuthorForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Автора додано.")
            return redirect("author_list")
    else:
        form = AuthorForm()
    return render(request, "quotes_app/author_form.html", {"form": form})


@login_required
def quote_add(request):
    if request.method == "POST":
        form = QuoteForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Цитату додано.")
            return redirect("quote_list")
    else:
        form = QuoteForm()
    return render(request, "quotes_app/quote_form.html", {"form": form})


@login_required
@require_POST
def scrape_quotes(request):
    clear = request.POST.get("clear") == "1"
    try:
        scraper = QuotesScraper()
        stats = scraper.scrape_all(clear_existing=clear)
        messages.success(
            request,
            f"Скрапінг завершено: {stats['quotes']} нових цитат з {stats['pages']} сторінок.",
        )
    except Exception as exc:
        messages.error(request, f"Помилка скрапінгу: {exc}")
    return redirect("quote_list")
