from django.contrib import admin

from .models import Blog, Category, ContactMessage, SiteInfo


@admin.register(SiteInfo)
class SiteInfoAdmin(admin.ModelAdmin):
    """One row only, so no add or delete button."""

    def has_add_permission(self, request):
        return not SiteInfo.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("title", "icon", "order")
    list_editable = ("order",)


@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ("title", "date", "is_published")
    list_editable = ("is_published",)
    search_fields = ("title",)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "subject", "status", "free_class_from", "free_class_ends", "created_at")
    list_editable = ("status", "free_class_from")
    list_filter = ("status", "created_at")
    search_fields = ("name", "phone", "message")

    @admin.display(description="ফ্রি ক্লাস শেষ")
    def free_class_ends(self, message):
        return message.free_class_ends
