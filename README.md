# BookLog 개인 독서 기록 관리 서비스

## 프로젝트 개요
회원이 개인 계정으로 로그인하여 본인의 도서를 등록·조회·수정·삭제하고, 읽은 페이지 수로 독서 상태(읽을 예정 / 읽는 중 / 완독)를 관리하는 독립형 웹서비스입니다.
PC·모바일 웹 브라우저를 지원하는 한국어 반응형 화면을 제공하며, 외부 서비스 없이 SQLite 파일 하나로 동작합니다. 로컬 HTTP 시범 배포 전용입니다.

## 구현한 기능
| ID | 이름 |
| --- | --- |
| FEAT-001 | 회원가입 |
| FEAT-002 | 로그인 |
| FEAT-003 | 로그아웃 |
| FEAT-004 | 도서 등록 |
| FEAT-005 | 도서 조회 |
| FEAT-006 | 도서 정보 수정 |
| FEAT-007 | 도서 삭제 |
| FEAT-008 | 독서 상태 관리 |

## 기술 스택
- 프론트엔드: React, TypeScript, Vite (React Router)
- 백엔드: Python, FastAPI, Pydantic
- 데이터베이스: SQLite, SQLAlchemy
- 인증·인가: Argon2id, 서버 세션, HttpOnly 쿠키(SameSite=Lax), FastAPI Depends, 출처(Origin) 및 CSRF 토큰 검증
- 테스트: pytest(백엔드), Vitest(프론트엔드)

## 폴더 구조
```
.
├── Dockerfile              # Node로 화면 빌드 후 Python 이미지에 포함(다단계)
├── requirements.txt
├── pytest.ini
├── app/                    # FastAPI 백엔드
│   ├── main.py             # 앱 생성, /health, /version, 정적 화면·SPA 폴백
│   ├── config.py           # 환경변수 설정과 안내 문구
│   ├── db.py               # SQLAlchemy 모델(Account, AuthSession, Book)
│   ├── deps.py             # 세션 인증, 출처·CSRF 검증
│   ├── security.py         # Argon2id, 토큰 생성
│   ├── reading.py          # 독서 상태 계산
│   ├── schemas.py          # 입력 검증 스키마
│   └── routers/            # auth.py, books.py
├── tests/                  # pytest 테스트 (AC ID 포함)
└── frontend/               # React + Vite 화면
    └── src/                # App, AuthContext, api, pages/
```

## 설치·실행

### Docker (서비스 전체)
```bash
docker build -t booklog .
docker run --rm -p 8080:8000 -v booklog-data:/data booklog
```
브라우저에서 http://localhost:8080 으로 접속합니다. (컨테이너 내부 서버는 0.0.0.0:8000)
SQLite 파일은 `/data` 볼륨에 저장되어 컨테이너를 다시 만들어도 유지됩니다.

### 로컬 개발
```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
접속 주소: http://localhost:8000 (`/health` 200 `{"status":"ok"}`, `/version` 은 `GIT_SHA` 값을 반환)

화면 개발 서버(선택): `cd frontend && npm run dev` → http://localhost:5173 (`/api`는 8000 포트로 프록시)

## 테스트 실행
```bash
python -m pytest
cd frontend && npm install && npm test
```

## 환경변수
모든 환경변수는 기본값이 있어 설정하지 않아도 동작합니다.

| 이름 | 설명 |
| --- | --- |
| DB_PATH | SQLite 파일 경로 |
| STATIC_DIR | 빌드된 화면(index.html)이 있는 디렉터리 |
| GIT_SHA | `/version` 응답에 표시할 빌드 식별값 |
| SESSION_MINUTES | 세션 유효 시간(분, 자동 갱신 없음) |
| COOKIE_SECURE | `true`이면 인증 쿠키에 Secure 속성 사용(HTTPS 공개 시) |
| ALLOWED_ORIGINS | 서비스 Host 외에 허용할 출처 목록(쉼표 구분, 리버스 프록시용) |

## API 요약
`POST /api/auth/signup`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`,
`POST|GET /api/books`, `GET|PUT|DELETE /api/books/{id}`, `PUT /api/books/{id}/progress`.
모든 상태 변경 요청은 Origin 검증을, 인증이 필요한 요청은 `X-CSRF-Token` 헤더도 검증합니다.
