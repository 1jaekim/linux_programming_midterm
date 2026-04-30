"""summarizer 앱 URL."""
from django.urls import path

from . import views

urlpatterns = [
    # 홈 = 과목 목록
    path("", views.subject_list, name="subject_list"),

    # 과목 CRUD
    path("subjects/new/", views.subject_create, name="subject_create"),
    path("subjects/<int:pk>/", views.subject_detail, name="subject_detail"),
    path("subjects/<int:pk>/edit/", views.subject_update, name="subject_update"),
    path("subjects/<int:pk>/delete/", views.subject_delete, name="subject_delete"),

    # 강의 자료 업로드/조회
    path(
        "subjects/<int:subject_id>/upload/",
        views.lecture_upload,
        name="lecture_upload",
    ),
    path("lectures/<int:pk>/", views.lecture_detail, name="lecture_detail"),
    path("lectures/<int:pk>/delete/", views.lecture_delete, name="lecture_delete"),
    path(
        "lectures/<int:pk>/regenerate/",
        views.lecture_regenerate,
        name="lecture_regenerate",
    ),
]
