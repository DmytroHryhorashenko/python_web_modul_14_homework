from django.core.management.base import BaseCommand

from quotes_app.services.scraper import QuotesScraper


class Command(BaseCommand):
    help = "Scrape quotes.toscrape.com and populate the database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete all existing quotes, tags, and authors before scraping",
        )
        parser.add_argument(
            "--url",
            type=str,
            default=None,
            help="Base URL to scrape (default: settings.SCRAPE_SOURCE_URL)",
        )

    def handle(self, *args, **options):
        scraper = QuotesScraper(base_url=options["url"])
        stats = scraper.scrape_all(clear_existing=options["clear"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Done: {stats['quotes']} new quotes from {stats['pages']} pages."
            )
        )
