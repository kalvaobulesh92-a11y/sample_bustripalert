from django.contrib import admin

from .models import SupportTicket


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ("subject", "customer", "category", "status", "booking", "created_at")
    list_filter = ("category", "status", "created_at")
    search_fields = ("subject", "description", "customer__username", "customer__email")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    readonly_fields = ("customer", "booking", "created_at", "updated_at")
