from django.contrib import admin

from .models import ElderProfile


@admin.register(ElderProfile)
class ElderProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "age", "gender", "created_at")
    list_filter = ("gender",)
    search_fields = ("name", "owner__phone")
    raw_id_fields = ("owner",)
