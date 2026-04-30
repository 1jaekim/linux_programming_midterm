# 📚 Study Summarizer

> Gemini API를 이용해 **강의 PDF를 과목별로 자동 요약·정리**해주는 웹앱.
> 강의자료를 올리기만 하면 과목별로 미리 설정해 둔 프롬프트로 LLM에게 전달되어, 시험 대비용 마크다운 요약이 만들어집니다.

본 프로젝트는 LP-15 수업 예제(Django + PostgreSQL + Nginx + Docker Compose)의 **구조와 실행 방식은 그대로 따르되**, 게시판이 아닌 새로운 도메인(강의자료 요약)을 구현한 결과물입니다.

---

## 1. 핵심 기능

| 기능 | 설명 |
| --- | --- |
| 과목 관리 | 사용자별로 과목(예: 운영체제, 자료구조)을 CRUD |
| 과목별 프롬프트 | 과목마다 LLM에게 보낼 **프롬프트 템플릿**을 저장. 수학/역사 과목 등 성격에 맞춰 다르게 설정 가능 |
| PDF 업로드 | 업로드 즉시 텍스트 추출 → 프롬프트 합성 → Gemini 호출 |
| 자동 요약 | TL;DR · 주요 개념 · 핵심 내용 · 예상 시험 문제 5개를 마크다운으로 생성 |
| 요약 다시 생성 | 실패하거나 결과가 마음에 들지 않을 때 재시도 |
| 단순 로그인 | Django 내장 인증으로 사용자별 자료 분리 |

---

## 2. 기술 스택

- **Backend**: Django 5.0 (Python 3.11)
- **DB**: PostgreSQL 16
- **WSGI**: Gunicorn
- **Reverse proxy / static & media 서빙**: Nginx 1.27
- **Container 오케스트레이션**: Docker Compose
- **Frontend**: HTML, CSS, vanilla JS
- **외부 API**: Google Gemini (`google-generativeai`)
- **PDF 텍스트 추출**: `pypdf`
- **마크다운 렌더링**: `markdown` (서버에서 HTML로 변환)

---

## 3. 디렉터리 구조

```
study-summarizer/
├── docker-compose.yml          # 3개 서비스(db, web, nginx) 정의
├── .env.example                # 환경 변수 예시 (실제 사용 시 .env로 복사)
├── nginx/
│   ├── Dockerfile
│   └── nginx.conf              # /static/, /media/, / → web 프록시
└── web/
    ├── Dockerfile              # Python 3.11-slim 기반
    ├── requirements.txt
    ├── manage.py
    ├── config/                 # Django 프로젝트 설정
    │   ├── settings.py
    │   ├── urls.py
    │   ├── wsgi.py
    │   └── asgi.py
    ├── summarizer/             # 메인 앱
    │   ├── models.py           # Subject, Lecture, Summary
    │   ├── views.py            # 과목/강의 CRUD + 업로드 처리
    │   ├── forms.py            # SubjectForm, LectureUploadForm
    │   ├── urls.py
    │   ├── admin.py
    │   ├── services.py         # PDF 추출 + 프롬프트 합성 + Gemini 호출
    │   └── templates/          # base, subject_*, lecture_*, registration/login
    └── static/
        ├── css/style.css
        └── js/app.js
```

---

## 4. 데이터 모델

```
User (Django 기본)
  └─ Subject (과목)
       prompt_template ─ 과목별 LLM 프롬프트
       └─ Lecture (업로드된 PDF)
            status: pending / processing / done / failed
            └─ Summary (1:1) ─ Gemini가 만든 마크다운 요약
```

---

## 5. 동작 흐름

```
사용자가 PDF 업로드
        ↓
Django: Lecture(status=PROCESSING) 저장
        ↓
services.extract_text_from_pdf(pypdf)  → 본문 텍스트 추출
        ↓
services.build_prompt(과목별 프롬프트 + 자료 본문)
        ↓
services.call_gemini(GenerativeModel.generate_content)
        ↓
Summary 저장 (markdown) → status=DONE
        ↓
상세 페이지에서 markdown → HTML 렌더링하여 보기
```

키가 비어 있을 때(`GEMINI_API_KEY=`)는 더미 요약이 반환되어 흐름만 확인할 수 있게 되어 있습니다.

---

## 6. 실행 방법

### 6.1 사전 준비

1. Docker / Docker Compose 설치
2. Gemini API 키 발급 — <https://aistudio.google.com/app/apikey>
3. 환경 변수 파일 작성

```bash
cp .env.example .env
# .env 를 열어 GEMINI_API_KEY 와 SECRET_KEY 등을 채워 넣음
```

### 6.2 컨테이너 빌드 & 실행

```bash
docker compose up -d --build
```

기동되면 자동으로

- `python manage.py migrate`
- `python manage.py collectstatic --noinput`
- `gunicorn config.wsgi`

가 순서대로 수행됩니다.

### 6.3 관리자 계정 생성 (최초 1회)

```bash
docker compose exec web python manage.py createsuperuser
```

### 6.4 접속

- 웹앱: <http://localhost/>
- Admin: <http://localhost/admin/>

### 6.5 종료 / 재기동

```bash
docker compose down            # 컨테이너만 내림
docker compose down -v         # 볼륨까지 삭제 (DB 초기화)
docker compose up -d           # 다시 기동
```

---

## 7. 사용 시나리오

1. `/accounts/login/` 에서 로그인
2. 과목 추가 (예: "운영체제") — 프롬프트는 기본값 그대로 사용해도 되고, 과목 성격에 맞게 수정해도 됨
3. 과목 상세 → **+ PDF 업로드** → 자료 제목 + PDF 선택 → 업로드
4. 잠시 후 자동으로 요약 페이지로 이동, 마크다운 요약을 확인
5. 결과가 마음에 들지 않으면 **요약 다시 생성** 버튼으로 재시도

---

## 8. 트러블슈팅

| 증상 | 원인 / 조치 |
| --- | --- |
| 요약 페이지에 "GEMINI_API_KEY가 설정되지 않아 더미 요약…" 메시지 | `.env`의 `GEMINI_API_KEY`가 비어 있음. 키 추가 후 `docker compose restart web` |
| 업로드 시 `PDF에서 텍스트를 추출할 수 없습니다` | 스캔본(이미지) PDF는 미지원. OCR을 거친 PDF를 사용 |
| 502 Bad Gateway (Nginx) | `web` 컨테이너가 아직 기동 중. `docker compose logs -f web` 확인 |
| `CSRF verification failed` | `.env`의 `DJANGO_ALLOWED_HOSTS` 또는 settings의 `CSRF_TRUSTED_ORIGINS`에 접근 도메인을 추가 |

---

## 9. 보안 / 운영 메모

- 실제 배포 시에는 `.env`의 `DJANGO_DEBUG=False`, `SECRET_KEY` 변경, `ALLOWED_HOSTS` 명시.
- API 키는 **절대 코드에 하드코딩하지 않음**. `.env`만 사용하고 `.gitignore`에 포함.
- 미디어 파일(업로드된 PDF)은 named volume(`media_volume`)으로 컨테이너 외부에 보존됨.

---

## 10. 평가 항목 매핑

| 평가 항목 | 구현 위치 |
| --- | --- |
| 웹 애플리케이션 구조 이해 | `docker-compose.yml`의 3-tier 구성 (nginx → web → db), `config/settings.py` |
| DB-백엔드 연결 | `settings.DATABASES`(PostgreSQL), `summarizer/models.py` 의 ORM |
| 정적 파일 / 템플릿 | `nginx/nginx.conf` 의 `/static/`·`/media/` alias, `templates/`·`static/` 디렉터리 |
| Docker Compose 실행 | `docker compose up -d --build` 한 줄로 전체 기동 |
| 새로운 주제 | 게시판이 아닌 "강의 PDF 자동 요약기" 라는 명확한 도메인 |
