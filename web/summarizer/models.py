"""
모델 정의.

도메인:
  Subject  과목 (예: 운영체제, 자료구조 …)
    └─ Lecture  업로드된 PDF 강의자료
         └─ Summary  Gemini가 생성한 요약 (1:1)
"""
from django.conf import settings
from django.db import models
from django.urls import reverse


# ----- 기본 프롬프트 (과목 생성 시 초기값) -----
DEFAULT_PROMPT_TEMPLATE = """\
당신은 대학 수업 자료를 요약·정리해주는 학습 도우미입니다.
아래 강의 자료를 학생이 빠르게 복습할 수 있도록 정리해 주세요.

요구 사항:
1. 마크다운 형식으로 출력합니다.
2. 제일 위에 한 줄짜리 핵심 요약(TL;DR)을 작성합니다.
3. 그 다음에 '주요 개념' 섹션에서 핵심 개념을 불릿으로 정리합니다.
   - 용어는 굵게 표시하고, 한 줄 정의를 덧붙입니다.
4. '핵심 내용 정리' 섹션에서는 자료의 흐름을 단원/소제목별로 재구성합니다.
5. 마지막으로 '예상 시험 문제 5개'를 만들어, 각 문제 아래에 모범 답안을 적습니다.
6. 자료에 명시된 내용만 사용하고, 모르는 부분은 추측하지 마세요.
"""


class Subject(models.Model):
    """과목."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subjects",
        verbose_name="소유자",
    )
    name = models.CharField("과목명", max_length=80)
    description = models.CharField("설명", max_length=255, blank=True)
    prompt_template = models.TextField(
        "프롬프트 템플릿",
        default=DEFAULT_PROMPT_TEMPLATE,
        help_text="이 과목의 PDF를 요약할 때 LLM에게 전달되는 프롬프트입니다.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "과목"
        verbose_name_plural = "과목"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"], name="unique_subject_per_owner"
            )
        ]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("subject_detail", args=[self.pk])


def lecture_upload_path(instance: "Lecture", filename: str) -> str:
    """과목별 폴더로 업로드되도록 경로 구성."""
    return f"lectures/subject_{instance.subject_id}/{filename}"


class Lecture(models.Model):
    """업로드된 강의 PDF."""

    class Status(models.TextChoices):
        PENDING = "pending", "대기 중"
        PROCESSING = "processing", "처리 중"
        DONE = "done", "완료"
        FAILED = "failed", "실패"

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="lectures",
        verbose_name="과목",
    )
    title = models.CharField("자료 제목", max_length=120)
    pdf_file = models.FileField("PDF 파일", upload_to=lecture_upload_path)
    page_count = models.PositiveIntegerField("페이지 수", null=True, blank=True)
    status = models.CharField(
        "상태", max_length=16, choices=Status.choices, default=Status.PENDING
    )
    error_message = models.TextField("오류 메시지", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "강의 자료"
        verbose_name_plural = "강의 자료"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"[{self.subject.name}] {self.title}"

    def get_absolute_url(self) -> str:
        return reverse("lecture_detail", args=[self.pk])


class Summary(models.Model):
    """Gemini가 생성한 요약 결과."""

    lecture = models.OneToOneField(
        Lecture,
        on_delete=models.CASCADE,
        related_name="summary",
        verbose_name="강의 자료",
    )
    content_markdown = models.TextField("요약 (마크다운)")
    model_name = models.CharField("사용 모델", max_length=64, blank=True)
    prompt_used = models.TextField("사용된 프롬프트", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "요약"
        verbose_name_plural = "요약"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Summary of {self.lecture.title}"
