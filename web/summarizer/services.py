"""
PDF → 텍스트 추출 → 프롬프트 합성 → Gemini 호출 → Summary 저장.

이 모듈은 Django 모델과 외부 LLM(Gemini) 사이의 어댑터 역할만 합니다.
뷰에서는 summarize_lecture(lecture) 한 번만 부르면 됩니다.
"""
from __future__ import annotations

import logging
from io import BytesIO
from typing import Tuple

from django.conf import settings
from pypdf import PdfReader

from .models import Lecture, Summary

logger = logging.getLogger(__name__)

# 토큰 절약 + 안정성을 위해 너무 긴 PDF는 잘라서 보냄
MAX_CHARS_TO_LLM = 60_000


class SummarizationError(Exception):
    """요약 처리 중 발생한 사용자에게 보여줄 오류."""


# ----------------------------- PDF -----------------------------
def extract_text_from_pdf(file_obj) -> Tuple[str, int]:
    """PDF 파일에서 텍스트와 페이지 수를 추출.

    Args:
        file_obj: Django의 FieldFile (또는 file-like).

    Returns:
        (전체 텍스트, 페이지 수)
    """
    try:
        # FieldFile은 read()를 지원. BytesIO로 감싸 PdfReader에 전달.
        file_obj.open("rb")
        data = file_obj.read()
        file_obj.close()
    except Exception as exc:  # pragma: no cover
        raise SummarizationError(f"PDF 파일을 열 수 없습니다: {exc}") from exc

    try:
        reader = PdfReader(BytesIO(data))
    except Exception as exc:
        raise SummarizationError(f"PDF 파싱에 실패했습니다: {exc}") from exc

    pages_text = []
    for i, page in enumerate(reader.pages):
        try:
            pages_text.append(page.extract_text() or "")
        except Exception as exc:  # pragma: no cover
            logger.warning("페이지 %d 텍스트 추출 실패: %s", i + 1, exc)
            pages_text.append("")

    full_text = "\n\n".join(pages_text).strip()
    if not full_text:
        raise SummarizationError(
            "PDF에서 텍스트를 추출할 수 없습니다. 스캔본(이미지) PDF는 지원되지 않습니다."
        )
    return full_text, len(reader.pages)


# ----------------------------- 프롬프트 -----------------------------
def build_prompt(prompt_template: str, lecture_title: str, pdf_text: str) -> str:
    """과목별 프롬프트 + PDF 텍스트를 합쳐 최종 프롬프트를 만든다."""
    truncated = pdf_text
    if len(truncated) > MAX_CHARS_TO_LLM:
        truncated = (
            truncated[:MAX_CHARS_TO_LLM]
            + "\n\n[... 길이 제한으로 일부 내용이 잘렸습니다 ...]"
        )

    return (
        f"{prompt_template.strip()}\n\n"
        f"---\n"
        f"# 자료 제목\n{lecture_title}\n\n"
        f"# 자료 본문 (PDF에서 추출한 텍스트)\n"
        f"{truncated}\n"
    )


# ----------------------------- Gemini -----------------------------
def call_gemini(prompt: str) -> str:
    """Gemini API 호출. API 키가 없으면 안내 메시지를 그대로 반환(개발 편의)."""
    api_key = (settings.GEMINI_API_KEY or "").strip()
    model_name = settings.GEMINI_MODEL

    if not api_key:
        # 키가 없으면 동작은 하되, 더미 결과를 채워 넣어 흐름을 확인 가능하게 한다.
        logger.warning("GEMINI_API_KEY가 설정되지 않았습니다. 더미 요약을 반환합니다.")
        return (
            "> ⚠️ **`GEMINI_API_KEY`가 설정되지 않아 더미 요약이 반환되었습니다.**\n"
            "> `.env` 파일에 키를 채운 뒤 '요약 다시 생성'을 누르세요.\n\n"
            "## TL;DR\n자료 요약을 생성하려면 Gemini API 키가 필요합니다.\n\n"
            "## 주요 개념\n- **API 키**: AI Studio에서 발급받아 `.env`의 `GEMINI_API_KEY`에 설정합니다.\n"
        )

    try:
        import google.generativeai as genai
    except ImportError as exc:  # pragma: no cover
        raise SummarizationError(
            "google-generativeai 패키지가 설치되어 있지 않습니다."
        ) from exc

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(prompt)
    except Exception as exc:
        raise SummarizationError(f"Gemini 호출 실패: {exc}") from exc

    text = getattr(response, "text", None)
    if not text:
        # 안전 필터에 걸리거나 빈 응답인 경우
        raise SummarizationError(
            "Gemini가 빈 응답을 반환했습니다. 프롬프트나 자료 내용을 확인해 주세요."
        )
    return text.strip()


# ----------------------------- 메인 진입 -----------------------------
def summarize_lecture(lecture: Lecture) -> Summary:
    """업로드된 lecture를 요약하고 Summary 레코드를 생성/갱신해 반환."""
    logger.info("요약 시작: lecture_id=%s", lecture.pk)

    pdf_text, page_count = extract_text_from_pdf(lecture.pdf_file)
    if lecture.page_count != page_count:
        lecture.page_count = page_count
        lecture.save(update_fields=["page_count"])

    prompt = build_prompt(
        lecture.subject.prompt_template,
        lecture.title,
        pdf_text,
    )
    summary_text = call_gemini(prompt)

    summary, _ = Summary.objects.update_or_create(
        lecture=lecture,
        defaults={
            "content_markdown": summary_text,
            "model_name": settings.GEMINI_MODEL,
            "prompt_used": lecture.subject.prompt_template,
        },
    )
    logger.info("요약 완료: lecture_id=%s, summary_id=%s", lecture.pk, summary.pk)
    return summary
