from django.apps import AppConfig


class SummarizerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "summarizer"
    verbose_name = "강의 자료 요약기"
