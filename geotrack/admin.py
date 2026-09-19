from django.contrib import admin

from .models import LoginHistory


@admin.register(LoginHistory)
class LoginHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "ip_address", "city", "division", "country", "created_at")
    list_filter = ("country", "division")
    search_fields = ("user__username", "ip_address", "city", "division", "country")
    readonly_fields = [f.name for f in LoginHistory._meta.fields]

    def has_add_permission(self, request):
        return False  # entries are only created automatically via the login signal
