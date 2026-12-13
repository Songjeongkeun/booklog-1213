from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import (
    MSG_DUPLICATE_ID,
    MSG_LOGIN_FAILED,
    SESSION_COOKIE,
    load_settings,
)
from app.db import Account, AuthSession, get_db, utcnow
from app.deps import authed_write, get_current_session, verify_origin
from app.schemas import LoginRequest, SignupRequest
from app.security import (
    hash_password,
    hash_token,
    new_csrf_token,
    new_session_token,
    verify_dummy_password,
    verify_password,
)

from datetime import timedelta

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", status_code=201, dependencies=[Depends(verify_origin)])
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    """계정만 생성한다. 세션·쿠키는 발급하지 않는다."""
    if db.scalar(select(Account.id).where(Account.login_id == payload.login_id)):
        raise HTTPException(status_code=409, detail=MSG_DUPLICATE_ID)
    account = Account(
        login_id=payload.login_id, password_hash=hash_password(payload.password)
    )
    db.add(account)
    try:
        db.commit()
    except IntegrityError:
        # 동시 가입 경합으로 UNIQUE 위반이 난 경우
        db.rollback()
        raise HTTPException(status_code=409, detail=MSG_DUPLICATE_ID)
    return {"id": account.id, "login_id": account.login_id}


@router.post("/login", dependencies=[Depends(verify_origin)])
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    login_id, password = payload.login_id, payload.password
    failed = HTTPException(status_code=401, detail=MSG_LOGIN_FAILED)
    if (
        not isinstance(login_id, str)
        or not isinstance(password, str)
        or not login_id
        or not password
        or len(login_id) > 100
        or len(password) > 256
    ):
        raise failed

    account = db.scalar(select(Account).where(Account.login_id == login_id))
    if account is None:
        verify_dummy_password(password)
        raise failed
    if not verify_password(account.password_hash, password):
        raise failed

    settings = load_settings()
    now = utcnow()
    # 현재 브라우저의 기존 세션 무효화
    old_token = request.cookies.get(SESSION_COOKIE)
    if old_token:
        db.execute(
            update(AuthSession)
            .where(AuthSession.token_hash == hash_token(old_token))
            .where(AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
    # 해당 계정의 만료·무효화 세션 레코드 정리(인증 판정과는 무관)
    db.execute(
        delete(AuthSession).where(
            AuthSession.account_id == account.id,
            or_(AuthSession.revoked_at.is_not(None), AuthSession.expires_at <= now),
        )
    )
    token = new_session_token()
    session = AuthSession(
        account_id=account.id,
        token_hash=hash_token(token),
        csrf_token=new_csrf_token(),
        expires_at=now + timedelta(minutes=settings.session_minutes),
        created_at=now,
    )
    db.add(session)
    db.commit()  # 실패 시 예외 → 500, 쿠키는 아직 설정되지 않음

    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=settings.session_minutes * 60,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return {"login_id": account.login_id, "csrf_token": session.csrf_token}


@router.post("/logout", status_code=204)
def logout(
    session: AuthSession = Depends(authed_write), db: Session = Depends(get_db)
):
    session.revoked_at = utcnow()
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=load_settings().cookie_secure,
    )
    return response


@router.get("/me")
def me(session: AuthSession = Depends(get_current_session)):
    """현재 세션 확인과 CSRF 토큰 재조회. 만료 시각은 연장하지 않는다."""
    return {"login_id": session.account.login_id, "csrf_token": session.csrf_token}
