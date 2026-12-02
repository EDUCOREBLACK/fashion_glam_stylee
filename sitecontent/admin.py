from django.contrib import admin

from .models import MenuItem, Review, SiteSettings, Story


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ("site_name", "tagline", "updated_at")

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("label", "location", "position", "is_active")
    list_editable = ("position", "is_active")
    list_filter = ("location", "is_active")
    search_fields = ("label", "url")


@admin.register(Story)
class StoryAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "is_published", "published_at")
    list_filter = ("is_published",)
    search_fields = ("title", "excerpt", "body")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "author_name",
        "rating",
        "is_featured",
        "is_published",
        "created_at",
    )
    list_filter = ("is_published", "is_featured", "rating")
    search_fields = ("author_name", "text")
