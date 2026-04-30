# 📚 Study Summarizer

> Gemini API를 이용해 **강의 PDF를 과목별로 자동 요약·정리**해주는 웹앱.
> 강의자료를 올리기만 하면 과목별로 미리 설정해 둔 프롬프트로 LLM에게 전달되어, 시험 대비용 마크다운 요약이 만들어집니다.

본 프로젝트는 LP-15 수업 예제(Django + PostgreSQL + Nginx + Docker Compose)의 **구조와 실행 방식은 그대로 따르되**, 게시판이 아닌 새로운 도메인(강의자료 요약)을 구현한 결과물입니다.

---

## 0. 프로젝트 동기

평소 강의 자료로 공부하면서 직접 겪었던 두 가지 불편함에서 출발했습니다.

**(1) 강의 자료의 저작권 문제**
교수님이 배포하시는 강의 PPT·PDF 는 외부 공개·재배포가 금지된 경우가 대부분입니다. 그런데 ChatGPT·Gemini 같은 공개 LLM 서비스에 자료를 그대로 업로드하면, 입력한 내용이 외부 서버로 전송·로깅될 수 있어 저작권 측면에서 부담이 큽니다. 본 서비스는 **사용자 본인이 운영하는 서버(AWS Lightsail) 안에서만** PDF 가 처리되며, Gemini API 에는 추출된 텍스트만 전송되고, 원본 PDF 는 자기 서버의 `media_volume` 에만 보관됩니다. 자료의 보관·관리 주체가 외부 SaaS 가 아니라 **사용자 자신**이라는 점이 가장 큰 차이입니다.

**(2) LLM 요약 결과를 저장·관리하기 어려운 문제**
LLM 으로 요약을 받는 것 자체는 누구나 하지만, 받은 요약을 **나중에 다시 찾아보기 위해 정리해 두는 일**은 의외로 번거롭습니다. 채팅 히스토리는 시간순으로만 쌓여 검색이 불편하고, 메모 앱·노션 등에 따로 옮겨 적자니 이중 작업이 됩니다. 본 서비스는 요약 결과를 PostgreSQL 에 **과목 → 강의 → 요약** 단위로 구조화해 영구 저장하고, Markdown 을 HTML 로 렌더링해 가독성 있게 보여주기 때문에, 시험 기간에 *"3주차 운영체제 강의 요약"* 같은 단위로 바로 다시 꺼내볼 수 있습니다.

요약하면, 본 서비스의 핵심 가치는 **"내 강의 자료를 내 서버에서 안전하게 요약하고, 그 요약을 잃어버리지 않게 모아두는 것"** 입니다.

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
- **클라우드 호스팅**: AWS Lightsail (Ubuntu 24.04 LTS)

---

## 3. 디렉터리 구조

```
study-summarizer/
├── docker-compose.yml          # 3개 서비스(db, web, nginx) 정의
├── .env.example                # 환경 변수 예시 (실제 사용 시 .env로 복사)
├── .gitignore                  # .env, get-docker.sh 등 비공개 파일 차단
├── nginx/
│   ├── Dockerfile
│   └── nginx.conf              # /static/, /media/, / → web 프록시
└── web/
    ├── Dockerfile              # Python 3.11-slim 기반
    ├── .dockerignore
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

## 6. 실행 방법 (로컬)

### 6.1 사전 준비

1. Docker / Docker Compose 설치
2. Gemini API 키 발급 — <https://aistudio.google.com/apikey>
3. 환경 변수 파일 작성 (다음 §6.2 참고)

### 6.2 환경 변수 채우기 — 가장 중요

레포에는 실제 키가 아닌 **템플릿(`.env.example`)** 만 들어있습니다. 클론한 뒤 본인 환경에 맞춰 직접 값을 채워야 컨테이너가 정상 기동됩니다.

```bash
cp .env.example .env
nano .env       # 또는 vi / VS Code 등 원하는 에디터로 열기
```

각 변수 채우는 법:

| 변수 | 채우는 방법 | 예시 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | 터미널에서 `python3 -c "import secrets; print(secrets.token_urlsafe(60))"` 실행 후 결과를 그대로 붙여넣기 | `xK7fQ9...총 60자 이상의 랜덤 문자열` |
| `DJANGO_DEBUG` | 로컬 개발 시 `True`, AWS Lightsail 등 운영 배포 시 반드시 `False` | `True` / `False` |
| `ALLOWED_HOSTS` | 접속할 호스트를 콤마로 나열. 로컬은 그대로 두고, 서버 배포 시 정적 IP 추가 | `localhost,127.0.0.1,3.38.125.158` |
| `POSTGRES_DB` | DB 이름. 기본값 그대로 사용 가능 | `study_db` |
| `POSTGRES_USER` | DB 사용자명. 기본값 그대로 사용 가능 | `study_user` |
| `POSTGRES_PASSWORD` | **반드시 본인이 정한 임의 비밀번호로 변경** (운영 시 더더욱) | `Xy7!p2Lq9$Mn` |
| `POSTGRES_HOST` | Compose 서비스명을 그대로 사용. 절대 변경 X | `db` |
| `POSTGRES_PORT` | PostgreSQL 기본 포트 | `5432` |
| `GEMINI_API_KEY` | <https://aistudio.google.com/apikey> 접속 → **Create API key** → 발급된 키를 복사해 붙여넣기 | `AIzaSy...` 로 시작하는 39자 문자열 |

> **주의사항**
> - `.env` 는 `.gitignore` 에 등록돼 있어 커밋되지 않습니다. 절대 GitHub 에 올리지 마세요.
> - `GEMINI_API_KEY` 가 비어 있으면 실제 LLM 호출 대신 **더미 요약**이 반환됩니다 (흐름 확인용).
> - 값을 변경한 뒤에는 `docker compose up -d --force-recreate web` 으로 재시작해야 적용됩니다 (단순 `restart` 는 `.env` 를 다시 읽지 않음).

### 6.3 컨테이너 빌드 & 실행

```bash
docker compose up -d --build
```

기동되면 자동으로

- `python manage.py migrate`
- `python manage.py collectstatic --noinput`
- `gunicorn config.wsgi`

가 순서대로 수행됩니다.

### 6.4 관리자 계정 생성 (최초 1회)

```bash
docker compose exec web python manage.py createsuperuser
```

### 6.5 접속

- 웹앱: <http://localhost/>
- Admin: <http://localhost/admin/>

### 6.6 종료 / 재기동

```bash
docker compose down            # 컨테이너만 내림
docker compose down -v         # 볼륨까지 삭제 (DB 초기화)
docker compose up -d           # 다시 기동
```

---

## 7. AWS Lightsail 배포

본 프로젝트는 AWS Lightsail 의 Ubuntu 인스턴스에 Docker Compose 로 배포되어 외부에서 접속 가능합니다. 아래 절차는 실제로 운영 환경을 구축한 순서를 그대로 정리한 것입니다.

### 7.1 인스턴스 생성

1. [Lightsail 콘솔](https://lightsail.aws.amazon.com/) → **Create instance**
2. Region: `ap-northeast-2 (Seoul)`
3. Blueprint: **OS Only → Ubuntu 24.04 LTS**
4. SSH key: 본인 키페어 선택 (또는 새로 생성)
5. Instance plan: **$5/mo 이상 권장** (1 GB RAM 이상 — Docker 빌드 OOM 방지)

### 7.2 정적 IP 할당

콘솔 → **Networking** → **Create static IP** → 인스턴스에 attach.
재부팅해도 IP 가 유지되어 `ALLOWED_HOSTS` 관리가 편해집니다.

### 7.3 방화벽 (IPv4 Firewall)

콘솔 → 인스턴스 → **Networking** → **Add rule**

| Application | Protocol | Port |
| --- | --- | --- |
| SSH | TCP | 22 |
| HTTP | TCP | 80 |
| HTTPS (선택) | TCP | 443 |

### 7.4 SSH 접속

```bash
chmod 400 ~/Downloads/<your-key>.pem
ssh -i ~/Downloads/<your-key>.pem ubuntu@<PUBLIC_IP>
```

### 7.5 Docker / Docker Compose 설치

```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

sudo usermod -aG docker $USER
sudo systemctl enable --now docker

exit   # 그룹 적용을 위해 재접속
```

다시 SSH 접속 후 확인:

```bash
docker --version
docker compose version
docker run hello-world
```

> `get-docker.sh` 는 단순 설치 스크립트이므로 레포에는 커밋하지 않습니다 (`.gitignore` 에 포함).

### 7.6 코드 클론 & 환경변수

```bash
cd ~
git clone https://github.com/1jaekim/linux_programming_midterm.git
cd linux_programming_midterm

cp .env.example .env
nano .env
```

운영 환경에서는 §6.2 표의 값들을 다음 기준으로 채웁니다:

```env
DJANGO_DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1,<PUBLIC_IP>
DJANGO_SECRET_KEY=<랜덤 50자 이상>
POSTGRES_PASSWORD=<강한 비밀번호>
GEMINI_API_KEY=<본인 키>
```

`SECRET_KEY` 랜덤 생성:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(60))"
```

### 7.7 빌드 및 실행

```bash
docker compose up -d --build

docker compose exec web python manage.py migrate
docker compose exec web python manage.py collectstatic --noinput
docker compose exec web python manage.py createsuperuser
```

브라우저에서 **`http://<PUBLIC_IP>` (정적 IP) 로 직접 접속**하면 로그인 페이지가 나옵니다.

> 본 프로젝트는 별도의 도메인 / 공인 DNS 를 등록하지 않았습니다. 외부 접속은 Lightsail 정적 IP 주소를 그대로 사용합니다. (도메인을 붙이고 싶다면 가비아·Cloudflare 등에서 도메인 구매 후 A 레코드를 정적 IP 로 지정하고, `.env` 의 `ALLOWED_HOSTS` 에 도메인 추가 → `docker compose up -d --force-recreate web`.)

### 7.8 운영 중 자주 쓰는 명령

```bash
# 컨테이너 상태
docker compose ps

# 로그 확인
docker compose logs -f web
docker compose logs --tail=100 nginx

# .env 변경 후 재기동 (단순 restart 는 .env 재로딩 안 함)
docker compose up -d --force-recreate web

# 코드 업데이트 후 재배포
git pull
docker compose up -d --build
```

### 7.9 1 GB 인스턴스에서 빌드 OOM 발생 시 (swap 추가)

Lightsail $5 플랜처럼 RAM 이 작은 인스턴스에서 `docker compose build` 도중 `Killed` 가 뜨면 swap 을 추가합니다.

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

---

## 8. 사용 시나리오

1. `/accounts/login/` 에서 로그인
2. 과목 추가 (예: "운영체제") — 프롬프트는 기본값 그대로 사용해도 되고, 과목 성격에 맞게 수정해도 됨
3. 과목 상세 → **+ PDF 업로드** → 자료 제목 + PDF 선택 → 업로드
4. 잠시 후 자동으로 요약 페이지로 이동, 마크다운 요약을 확인
5. 결과가 마음에 들지 않으면 **요약 다시 생성** 버튼으로 재시도

---

## 9. 트러블슈팅

| 증상 | 원인 / 조치 |
| --- | --- |
| 요약 페이지에 "GEMINI_API_KEY가 설정되지 않아 더미 요약…" 메시지 | `.env`의 `GEMINI_API_KEY`가 비어 있음. 키 추가 후 `docker compose up -d --force-recreate web` |
| 업로드 시 `PDF에서 텍스트를 추출할 수 없습니다` | 스캔본(이미지) PDF는 미지원. OCR을 거친 PDF를 사용 |
| 502 Bad Gateway (Nginx) | `web` 컨테이너가 아직 기동 중. `docker compose logs -f web` 확인 |
| `CSRF verification failed` | `.env`의 `ALLOWED_HOSTS` 또는 settings의 `CSRF_TRUSTED_ORIGINS`에 접근 도메인을 추가 |
| `DisallowedHost` 에러 (Lightsail) | `.env`의 `ALLOWED_HOSTS` 에 접속 IP/도메인 미포함. 변경 후 `docker compose up -d --force-recreate web` |
| `git push` 시 `Password authentication is not supported` | GitHub HTTPS 인증은 PAT 필요. <https://github.com/settings/tokens> 에서 `repo` scope 토큰 생성 후 비밀번호 자리에 입력 |
| Docker 빌드 중 `Killed` (OOM) | Lightsail 1 GB 인스턴스에서 발생. 위 7.9 의 swap 추가 절차 참고 |

---

## 10. 보안 / 운영 메모

- 실제 배포 시에는 `.env`의 `DJANGO_DEBUG=False`, `SECRET_KEY` 변경, `ALLOWED_HOSTS` 명시.
- API 키는 **절대 코드에 하드코딩하지 않음**. `.env`만 사용하고 `.gitignore`에 포함.
- 미디어 파일(업로드된 PDF)은 named volume(`media_volume`)으로 컨테이너 외부에 보존됨.
- DB 컨테이너의 `5432` 포트는 호스트로 노출하지 않고 Compose 내부 네트워크에서만 접근.
- HTTPS 가 필요할 경우 Nginx 앞단에 Certbot (Let's Encrypt) 을 붙여 자동 갱신 구성을 권장.

---

## 11. 평가 항목 매핑

| 평가 항목 | 구현 위치 |
| --- | --- |
| 웹 애플리케이션 구조 이해 | `docker-compose.yml`의 3-tier 구성 (nginx → web → db), `config/settings.py` |
| DB-백엔드 연결 | `settings.DATABASES`(PostgreSQL), `summarizer/models.py` 의 ORM |
| 정적 파일 / 템플릿 | `nginx/nginx.conf` 의 `/static/`·`/media/` alias, `templates/`·`static/` 디렉터리 |
| Docker Compose 실행 | `docker compose up -d --build` 한 줄로 전체 기동 |
| 클라우드 배포 | AWS Lightsail Ubuntu 인스턴스 + 정적 IP + 방화벽 설정 (§7) |
| 새로운 주제 | 게시판이 아닌 "강의 PDF 자동 요약기" 라는 명확한 도메인 |
