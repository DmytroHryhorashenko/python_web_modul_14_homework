import os
import sys
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from quotes_app.models import Author, Quote, Tag


class Command(BaseCommand):
    help = "Migrate authors and quotes from MongoDB (mongoengine) to Django database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing quotes, tags, and authors before import",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        hw_dir = Path(__file__).resolve().parents[4] / "hw-mongodb-rabbit"
        if str(hw_dir) not in sys.path:
            sys.path.insert(0, str(hw_dir))

        os.chdir(hw_dir)

        try:
            import connect  # noqa: F401
            from models import Author as MongoAuthor
            from models import Quote as MongoQuote
        except ImportError as exc:
            self.stderr.write(
                self.style.ERROR(
                    f"Cannot import MongoDB models from {hw_dir}: {exc}\n"
                    "Use: python manage.py load_json_data"
                )
            )
            return

        if options["clear"]:
            Quote.objects.all().delete()
            Tag.objects.all().delete()
            Author.objects.all().delete()
            self.stdout.write("Cleared existing data.")

        author_map = {}
        for mongo_author in MongoAuthor.objects:
            author, _ = Author.objects.update_or_create(
                fullname=mongo_author.fullname,
                defaults={
                    "born_date": mongo_author.born_date or "",
                    "born_location": mongo_author.born_location or "",
                    "description": mongo_author.description or "",
                },
            )
            author_map[str(mongo_author.id)] = author

        created = 0
        for mongo_quote in MongoQuote.objects:
            mongo_author_id = str(mongo_quote.author.id)
            author = author_map.get(mongo_author_id)
            if not author:
                continue

            quote, was_created = Quote.objects.get_or_create(
                text=mongo_quote.quote,
                author=author,
            )
            if not was_created:
                continue

            tags = []
            for name in mongo_quote.tags or []:
                tag, _ = Tag.objects.get_or_create(name=name)
                tags.append(tag)
            quote.tags.set(tags)
            created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Migrated {len(author_map)} authors and {created} quotes from MongoDB."
            )
        )
