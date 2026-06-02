from django.conf import settings
from django.db.models import Count

from .models import Tag


def top_tags(request):
    tags = (
        Tag.objects.annotate(quote_count=Count("quotes"))
        .filter(quote_count__gt=0)
        .order_by("-quote_count", "name")[: settings.TOP_TAGS_COUNT]
    )
    return {"top_tags": tags}
