import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from quotes_app.models import Author, Quote, Tag


class Command(BaseCommand):
    help = "Load authors and quotes from hw-mongodb-rabbit JSON files into PostgreSQL/SQLite."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            type=str,
            default=None,
            help="Path to directory with authors.json and quotes.json",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing quotes, tags, and authors before import",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        base = Path(__file__).resolve().parents[4]
        data_dir = Path(options["data_dir"]) if options["data_dir"] else base / "hw-mongodb-rabbit" / "data"

        authors_path = data_dir / "authors.json"
        quotes_path = data_dir / "quotes.json"

        if not authors_path.exists() or not quotes_path.exists():
            self.stderr.write(
                self.style.ERROR(f"JSON files not found in {data_dir}. Run Scrapy first.")
            )
            return

        if options["clear"]:
            Quote.objects.all().delete()
            Tag.objects.all().delete()
            Author.objects.all().delete()
            self.stdout.write("Cleared existing data.")

        with authors_path.open(encoding="utf-8") as f:
            authors_data = json.load(f)
        with quotes_path.open(encoding="utf-8") as f:
            quotes_data = json.load(f)

        author_map = {}
        for item in authors_data:
            author, _ = Author.objects.update_or_create(
                fullname=item["fullname"],
                defaults={
                    "born_date": item.get("born_date", ""),
                    "born_location": item.get("born_location", ""),
                    "description": item.get("description", ""),
                },
            )
            author_map[item["fullname"]] = author

        created_quotes = 0
        for item in quotes_data:
            author = author_map.get(item["author"])
            if not author:
                author, _ = Author.objects.get_or_create(
                    fullname=item["author"],
                    defaults={"description": ""},
                )
                author_map[item["author"]] = author

            quote, created = Quote.objects.get_or_create(
                text=item["quote"],
                author=author,
            )
            if not created:
                continue

            tags = []
            for name in item.get("tags", []):
                tag, _ = Tag.objects.get_or_create(name=name)
                tags.append(tag)
            quote.tags.set(tags)
            created_quotes += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {len(author_map)} authors and {created_quotes} new quotes from JSON."
            )
        )
