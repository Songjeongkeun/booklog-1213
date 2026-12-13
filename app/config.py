"""환경변수 기반 설정. 모든 값은 기본값이 있어 환경변수 없이도 동작한다."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

# 사용자 안내 문구 (기획서 예외 처리 표 기준)
MSG_INVALID = "입력값을 확인해 주세요."
MSG_DUPLICATE_ID = "이미 사용 중인 아이디입니다."
MSG_LOGIN_FAILED = "아이디 또는 비밀번호를 확인해 주세요."
MSG_LOGIN_REQUIRED = "로그인해 주세요."
MSG_BOOK_NOT_FOUND = "해당 도서를 찾을 수 없습니다."
MSG_FORBIDDEN = "요청을 처리할 수 없습니다."
MSG_SAVE_FAILED = "저장에 실패했습니다. 다시 시도해 주세요."

SESSION_COOKIE = "booklog_session"


@dataclass(frozen=True)
class Settings:
    db_path: str
    git_sha: str
    static_dir: str
    session_minutes: int
    cookie_secure: bool
    allowed_origins: tuple


def _int_env(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, default))
        return value if value > 0 else default
    except (TypeError, ValueError):
        return default


def load_settings() -> Settings:
    origins = tuple(
        o.strip().rstrip("/")
        for o in os.environ.get("ALLOWED_ORIGINS", "").split(",")
        if o.strip()
    )
    return Settings(
        db_path=os.environ.get("DB_PATH", str(ROOT_DIR / "data" / "booklog.db")),
        git_sha=os.environ.get("GIT_SHA", "unknown"),
        static_dir=os.environ.get("STATIC_DIR", str(ROOT_DIR / "frontend" / "dist")),
        # 세션 유효 시간(분). 기획: 60분, 자동 갱신 없음.
        session_minutes=_int_env("SESSION_MINUTES", 60),
        # 로컬 HTTP에서는 Secure 미사용. 외부 공개(HTTPS) 시 true로 설정.
        cookie_secure=os.environ.get("COOKIE_SECURE", "false").lower() == "true",
        allowed_origins=origins,
    )
