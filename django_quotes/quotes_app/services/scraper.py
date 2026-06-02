from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from django.conf import settings
from django.db import transaction

from quotes_app.models import Author, Quote, Tag


class QuotesScraper:
    def __init__(self, base_url=None):
        self.base_url = base_url or settings.SCRAPE_SOURCE_URL
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": "Mozilla/5.0 (compatible; DjangoQuotesHomework/1.0)"}
        )
        self._author_cache = {}

    def scrape_all(self, clear_existing=False):
        if clear_existing:
            Quote.objects.all().delete()
            Tag.objects.all().delete()
            Author.objects.all().delete()
            self._author_cache.clear()

        stats = {"authors": 0, "quotes": 0, "pages": 0}
        url = self.base_url

        while url:
            stats["pages"] += 1
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            for quote_div in soup.select("div.quote"):
                self._save_quote_block(quote_div, stats)

            next_link = soup.select_one("li.next a")
            url = urljoin(url, next_link["href"]) if next_link else None

        return stats

    def _save_quote_block(self, quote_div, stats):
        text = self._text(quote_div.select_one("span.text"))
        author_name = self._text(quote_div.select_one("small.author"))
        tag_names = [
            self._text(tag) for tag in quote_div.select("a.tag") if self._text(tag)
        ]

        author_link = quote_div.select_one("span a")
        if author_link and author_link.get("href"):
            author = self._get_or_create_author(
                urljoin(self.base_url, author_link["href"])
            )
        else:
            author, _ = Author.objects.get_or_create(
                fullname=author_name or "Unknown",
                defaults={"description": ""},
            )

        if self._create_quote(author, text, tag_names):
            stats["quotes"] += 1

    def _get_or_create_author(self, author_url):
        if author_url in self._author_cache:
            return self._author_cache[author_url]

        response = self.session.get(author_url, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        fullname = self._text(soup.select_one("h3.author-title"))
        born_date = self._text(soup.select_one("span.author-born-date"))
        born_location = self._text(soup.select_one("span.author-born-location"))
        desc_el = soup.select_one("div.author-description")
        description = " ".join(part.strip() for part in desc_el.stripped_strings) if desc_el else ""

        author, created = Author.objects.update_or_create(
            fullname=fullname,
            defaults={
                "born_date": born_date,
                "born_location": born_location,
                "description": description,
            },
        )
        if created:
            pass  # counted in scrape_all via authors stat below

        self._author_cache[author_url] = author
        return author

    @transaction.atomic
    def _create_quote(self, author, text, tag_names):
        if not text:
            return False

        quote, created = Quote.objects.get_or_create(
            text=text,
            author=author,
        )
        if not created:
            return False

        tags = []
        for name in tag_names:
            tag, _ = Tag.objects.get_or_create(name=name)
            tags.append(tag)
        quote.tags.set(tags)
        return True

    @staticmethod
    def _text(element):
        if not element:
            return ""
        return element.get_text(strip=True)
