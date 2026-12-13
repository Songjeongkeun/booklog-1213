"""세션 인증, 출처 검증, CSRF 검증 의존성."""
import hmac
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import MSG_FORBIDDEN, MSG_LOGIN_REQUIRED, SESSION_COOKIE, load_settings
from app.db import AuthSession, get_db, utcnow
from app.security import hash_token


def _forbidden() -> HTTPException:
    return HTTPException(status_code=403, detail=MSG_FORBIDDEN)


def verify_origin(request: Request) -> None:
    """Origin(없으면 Referer)이 서비스 출처와 같은지 검증한다. 둘 다 없으면 거부."""
    origin = request.headers.get("origin")
    if origin is None:
        referer = request.headers.get("referer")
        if not referer:
            raise _forbidden()
        parts = urlsplit(referer)
        origin = f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""
    origin = origin.rstrip("/")
    if origin in load_settings().allowed_origins:
        return
    parts = urlsplit(origin)
    host = request.headers.get("host")
    if (
        parts.scheme in ("http", "https")
        and parts.netloc
        and host
        and parts.netloc.lower() == host.lower()
    ):
        return
    raise _forbidden()


def get_current_session(request: Request, db: Session = Depends(get_db)) -> AuthSession:
    """쿠키 토큰을 해시해 유효(미무효화·미만료)한 세션을 반환한다. 아니면 401."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail=MSG_LOGIN_REQUIRED)
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == hash_token(token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > utcnow(),
        )
    )
    if session is None:
        raise HTTPException(status_code=401, detail=MSG_LOGIN_REQUIRED)
    return session


def verify_csrf(request: Request, session: AuthSession) -> None:
    header = request.headers.get("x-csrf-token")
    if not header or not hmac.compare_digest(
        header.encode("utf-8"), session.csrf_token.encode("utf-8")
    ):
        raise _forbidden()


def authed_write(request: Request, db: Session = Depends(get_db)) -> AuthSession:
    """인증이 필요한 상태 변경 요청: 출처 → 세션 → CSRF 순서로 검증한다."""
    verify_origin(request)
    session = get_current_session(request, db)
    verify_csrf(request, session)
    return session
