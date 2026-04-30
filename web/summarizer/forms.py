"""ModelForm 정의."""
from django import forms

from .models import Lecture, Subject


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["name", "description", "prompt_template"]
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "input", "placeholder": "예: 운영체제"}
            ),
            "description": forms.TextInput(
                attrs={"class": "input", "placeholder": "이 과목에 대한 간단한 설명 (선택)"}
            ),
            "prompt_template": forms.Textarea(
                attrs={"class": "textarea", "rows": 10}
            ),
        }
        labels = {
            "name": "과목명",
            "description": "설명",
            "prompt_template": "이 과목의 요약 프롬프트",
        }


class LectureUploadForm(forms.ModelForm):
    class Meta:
        model = Lecture
        fields = ["title", "pdf_file"]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "input", "placeholder": "예: 1주차 - 프로세스와 스레드"}
            ),
            "pdf_file": forms.FileInput(attrs={"accept": "application/pdf"}),
        }
        labels = {"title": "자료 제목", "pdf_file": "PDF 파일"}

    def clean_pdf_file(self):
        f = self.cleaned_data["pdf_file"]
        # 확장자 + content_type 둘 다 체크
        name_ok = f.name.lower().endswith(".pdf")
        type_ok = getattr(f, "content_type", "").lower() in (
            "application/pdf",
            "application/x-pdf",
        )
        if not (name_ok or type_ok):
            raise forms.ValidationError("PDF 파일만 업로드할 수 있습니다.")
        return f
