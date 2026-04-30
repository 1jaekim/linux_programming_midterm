from django.contrib import admin

from .models import Lecture, Subject, Summary


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "created_at")
    list_filter = ("owner",)
    search_fields = ("name", "description")


@admin.register(Lecture)
class LectureAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "status", "page_count", "created_at")
    list_filter = ("status", "subject")
    search_fields = ("title",)
    readonly_fields = ("page_count", "status", "error_message", "created_at")


@admin.register(Summary)
class SummaryAdmin(admin.ModelAdmin):
    list_display = ("lecture", "model_name", "created_at")
    search_fields = ("lecture__title",)
    readonly_fields = ("created_at",)
