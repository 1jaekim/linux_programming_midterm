"""summarizer 앱 뷰."""
import logging

import markdown as md
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import LectureUploadForm, SubjectForm
from .models import Lecture, Subject, Summary
from .services import SummarizationError, summarize_lecture

logger = logging.getLogger(__name__)


# ----------------------------- 과목 -----------------------------
@login_required
def subject_list(request):
    """로그인한 사용자의 과목 목록."""
    subjects = (
        Subject.objects.filter(owner=request.user)
        .prefetch_related("lectures")
        .order_by("name")
    )
    return render(request, "summarizer/subject_list.html", {"subjects": subjects})


@login_required
def subject_create(request):
    if request.method == "POST":
        form = SubjectForm(request.POST)
        if form.is_valid():
            subject = form.save(commit=False)
            subject.owner = request.user
            subject.save()
            messages.success(request, f"'{subject.name}' 과목을 만들었습니다.")
            return redirect(subject)
    else:
        form = SubjectForm()
    return render(
        request,
        "summarizer/subject_form.html",
        {"form": form, "mode": "create"},
    )


@login_required
def subject_detail(request, pk: int):
    subject = get_object_or_404(Subject, pk=pk, owner=request.user)
    lectures = subject.lectures.select_related("summary").all()
    return render(
        request,
        "summarizer/subject_detail.html",
        {"subject": subject, "lectures": lectures},
    )


@login_required
def subject_update(request, pk: int):
    subject = get_object_or_404(Subject, pk=pk, owner=request.user)
    if request.method == "POST":
        form = SubjectForm(request.POST, instance=subject)
        if form.is_valid():
            form.save()
            messages.success(request, "과목 정보를 수정했습니다.")
            return redirect(subject)
    else:
        form = SubjectForm(instance=subject)
    return render(
        request,
        "summarizer/subject_form.html",
        {"form": form, "mode": "update", "subject": subject},
    )


@login_required
@require_POST
def subject_delete(request, pk: int):
    subject = get_object_or_404(Subject, pk=pk, owner=request.user)
    name = subject.name
    subject.delete()
    messages.success(request, f"'{name}' 과목을 삭제했습니다.")
    return redirect("subject_list")


# ----------------------------- 강의 자료 -----------------------------
@login_required
def lecture_upload(request, subject_id: int):
    subject = get_object_or_404(Subject, pk=subject_id, owner=request.user)
    if request.method == "POST":
        form = LectureUploadForm(request.POST, request.FILES)
        if form.is_valid():
            lecture: Lecture = form.save(commit=False)
            lecture.subject = subject
            lecture.status = Lecture.Status.PROCESSING
            lecture.save()

            # 동기 처리: 업로드와 동시에 Gemini 호출
            try:
                summarize_lecture(lecture)
                lecture.status = Lecture.Status.DONE
                lecture.save(update_fields=["status"])
                messages.success(request, "요약이 완료되었습니다.")
            except SummarizationError as exc:
                lecture.status = Lecture.Status.FAILED
                lecture.error_message = str(exc)
                lecture.save(update_fields=["status", "error_message"])
                logger.exception("요약 실패: %s", exc)
                messages.error(
                    request,
                    f"요약에 실패했습니다: {exc}. 강의 자료 페이지에서 다시 시도할 수 있습니다.",
                )
            return redirect(lecture)
    else:
        form = LectureUploadForm()

    return render(
        request,
        "summarizer/lecture_upload.html",
        {"form": form, "subject": subject},
    )


@login_required
def lecture_detail(request, pk: int):
    lecture = get_object_or_404(
        Lecture.objects.select_related("subject", "summary"),
        pk=pk,
        subject__owner=request.user,
    )
    summary_html = ""
    if hasattr(lecture, "summary") and lecture.summary:
        summary_html = md.markdown(
            lecture.summary.content_markdown,
            extensions=["fenced_code", "tables", "toc"],
        )
    return render(
        request,
        "summarizer/lecture_detail.html",
        {"lecture": lecture, "summary_html": summary_html},
    )


@login_required
@require_POST
def lecture_delete(request, pk: int):
    lecture = get_object_or_404(Lecture, pk=pk, subject__owner=request.user)
    subject_pk = lecture.subject_id
    lecture.delete()
    messages.success(request, "강의 자료를 삭제했습니다.")
    return redirect(reverse("subject_detail", args=[subject_pk]))


@login_required
@require_POST
def lecture_regenerate(request, pk: int):
    """요약 재생성 (실패한 경우 또는 다시 만들고 싶을 때)."""
    lecture = get_object_or_404(Lecture, pk=pk, subject__owner=request.user)
    # 기존 요약이 있으면 제거 후 재생성
    Summary.objects.filter(lecture=lecture).delete()
    lecture.status = Lecture.Status.PROCESSING
    lecture.error_message = ""
    lecture.save(update_fields=["status", "error_message"])
    try:
        summarize_lecture(lecture)
        lecture.status = Lecture.Status.DONE
        lecture.save(update_fields=["status"])
        messages.success(request, "요약을 다시 생성했습니다.")
    except SummarizationError as exc:
        lecture.status = Lecture.Status.FAILED
        lecture.error_message = str(exc)
        lecture.save(update_fields=["status", "error_message"])
        messages.error(request, f"요약 재생성 실패: {exc}")
    return HttpResponseRedirect(lecture.get_absolute_url())
