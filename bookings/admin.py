from django.contrib import admin

from .models import Booking, BookingUpdate


class BookingUpdateInline(admin.TabularInline):
    model = BookingUpdate
    extra = 0
    readonly_fields = ("author", "status_changed_to", "created_at")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "elder", "service", "caretaker", "status", "scheduled_at", "amount")
    list_filter = ("status", "service")
    search_fields = ("customer__phone", "elder__name", "caretaker__phone")
    raw_id_fields = ("customer", "elder", "service", "caretaker")
    readonly_fields = ("created_at", "updated_at")
    inlines = [BookingUpdateInline]


@admin.register(BookingUpdate)
class BookingUpdateAdmin(admin.ModelAdmin):
    list_display = ("booking", "author", "status_changed_to", "created_at")
    raw_id_fields = ("booking", "author")
