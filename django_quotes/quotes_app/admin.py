from django.contrib import admin

from .models import Author, Quote, Tag


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ("fullname", "born_date", "born_location")
    prepopulated_fields = {"slug": ("fullname",)}
    search_fields = ("fullname",)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ("short_text", "author")
    list_filter = ("author", "tags")
    search_fields = ("text", "author__fullname")
    filter_horizontal = ("tags",)

    @admin.display(description="Quote")
    def short_text(self, obj):
        return obj.text[:80]
