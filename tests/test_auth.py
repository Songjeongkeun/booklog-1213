from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import db
from app.config import SESSION_COOKIE
from app.db import Account, AuthSession, utcnow

ORIGIN = {"Origin": "http://testserver"}


def count(model):
    with db.new_session() as s:
        return s.scalar(select(func.count()).select_from(model))


# ---------- FEAT-001 회원가입 ----------


def test_AC_001_01_signup_creates_unique_account_without_login(new_user):
    a, b = new_user("alice01"), new_user("bob0001")
    ra, rb = a.signup(), b.signup()
    assert ra.status_code == 201 and rb.status_code == 201
    assert set(ra.json()) == {"id", "login_id"}
    assert ra.json()["id"] != rb.json()["id"]
    assert "set-cookie" not in ra.headers  # 가입만으로 로그인되지 않는다
    assert a.get("/api/auth/me").status_code == 401
    assert count(AuthSession) == 0
    with db.new_session() as s:
        acc = s.scalar(select(Account).where(Account.login_id == "alice01"))
        assert acc.password_hash.startswith("$argon2id$")
        assert "password1" not in acc.password_hash


def test_AC_001_02_duplicate_login_id_rejected(new_user):
    a = new_user("alice01")
    assert a.signup().status_code == 201
    r = new_user("alice01").signup("otherpass9")
    assert r.status_code == 409
    assert r.json()["detail"] == "이미 사용 중인 아이디입니다."
    assert count(Account) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"login_id": "abc", "password": "password1"},  # 3자
        {"login_id": "a" * 21, "password": "password1"},
        {"login_id": "Alice01", "password": "password1"},  # 대문자
        {"login_id": "alice_01", "password": "password1"},
        {"login_id": "alice01", "password": "short12"},  # 7자
        {"login_id": "alice01", "password": "a" * 65},
        {"login_id": "alice01", "password": "pass word1"},  # 공백
        {"login_id": "alice01"},
        {"password": "password1"},
        {"login_id": 12345, "password": "password1"},
    ],
)
def test_AC_001_02_invalid_input_creates_no_account(client, body):
    r = client.post("/api/auth/signup", json=body, headers=ORIGIN)
    assert r.status_code == 422
    assert r.json()["detail"] == "입력값을 확인해 주세요."
    assert count(Account) == 0


def test_AC_001_02_foreign_origin_or_missing_origin_rejected(client):
    body = {"login_id": "alice01", "password": "password1"}
    r = client.post("/api/auth/signup", json=body, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
    assert r.json()["detail"] == "요청을 처리할 수 없습니다."
    assert client.post("/api/auth/signup", json=body).status_code == 403
    assert count(Account) == 0
    # Origin이 없으면 Referer로 검증
    r = client.post("/api/auth/signup", json=body, headers={"Referer": "http://testserver/signup"})
    assert r.status_code == 201


def test_AC_001_02_db_failure_creates_no_account(client, monkeypatch):
    def boom(self, *a, **k):
        raise OperationalError("stmt", {}, Exception("disk full"))

    monkeypatch.setattr(Session, "commit", boom)
    r = client.post(
        "/api/auth/signup",
        json={"login_id": "alice01", "password": "password1"},
        headers=ORIGIN,
    )
    assert r.status_code == 500
    assert r.json()["detail"] == "저장에 실패했습니다. 다시 시도해 주세요."
    monkeypatch.undo()
    assert count(Account) == 0


# ---------- FEAT-002 로그인 ----------


def test_AC_002_01_login_creates_session_and_cookie(new_user):
    u = new_user()
    u.signup()
    r = u.login()
    assert r.status_code == 200
    assert r.json()["login_id"] == "alice01" and r.json()["csrf_token"]
    cookie = r.headers["set-cookie"].lower()
    assert SESSION_COOKIE in cookie
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "max-age=3600" in cookie and "secure" not in cookie
    me = u.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["csrf_token"] == u.csrf  # 새로고침 후 CSRF 복원
    with db.new_session() as s:
        row = s.scalar(select(AuthSession))
        # 토큰 원문이 아닌 해시만 저장
        assert row.token_hash != u.client.cookies.get(SESSION_COOKIE)
        delta = row.expires_at - row.created_at
        assert timedelta(minutes=59) < delta <= timedelta(minutes=60)


def test_AC_002_01_relogin_revokes_previous_session(new_user):
    u = new_user()
    u.signup()
    u.login()
    old = u.client.cookies.get(SESSION_COOKIE)
    old_csrf = u.csrf
    u.login()
    assert u.csrf != old_csrf
    r = u.client.get("/api/auth/me", headers={"Cookie": f"{SESSION_COOKIE}={old}"})
    assert r.status_code == 401
    assert u.get("/api/auth/me").status_code == 200


def test_AC_002_02_wrong_credentials_create_no_session(new_user, client):
    u = new_user()
    u.signup()
    wrong = u.login("wrongpass1")
    unknown = new_user("nobody1").login()
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "아이디 또는 비밀번호를 확인해 주세요."}
    assert "set-cookie" not in wrong.headers
    for body in ({}, {"login_id": "alice01"}, {"password": "password1"}, {"login_id": 1, "password": 2}):
        r = client.post("/api/auth/login", json=body, headers=ORIGIN)
        assert r.status_code == 401
    assert count(AuthSession) == 0


def test_AC_002_02_login_foreign_origin_rejected(new_user, client):
    u = new_user()
    u.signup()
    r = client.post(
        "/api/auth/login",
        json={"login_id": "alice01", "password": "password1"},
        headers={"Origin": "http://evil.example"},
    )
    assert r.status_code == 403
    assert count(AuthSession) == 0


def test_AC_002_02_login_db_failure_issues_no_cookie(new_user, monkeypatch):
    u = new_user()
    u.signup()

    def boom(self, *a, **k):
        raise OperationalError("stmt", {}, Exception("x"))

    monkeypatch.setattr(Session, "commit", boom)
    r = u.client.post(
        "/api/auth/login",
        json={"login_id": "alice01", "password": "password1"},
        headers=ORIGIN,
    )
    assert r.status_code == 500
    assert "set-cookie" not in r.headers
    monkeypatch.undo()
    assert count(AuthSession) == 0


# ---------- FEAT-003 로그아웃 ----------


def test_AC_003_01_logout_revokes_session_and_clears_cookie(make_user):
    u = make_user()
    r = u.post("/api/auth/logout")
    assert r.status_code == 204
    assert r.content == b""
    assert "max-age=0" in r.headers["set-cookie"].lower()
    with db.new_session() as s:
        assert s.scalar(select(AuthSession)).revoked_at is not None


def test_AC_003_01_logout_without_csrf_or_bad_origin_keeps_session(make_user):
    u = make_user()
    assert u.post("/api/auth/logout", csrf=False).status_code == 403
    assert u.post("/api/auth/logout", extra={"X-CSRF-Token": "wrong"}).status_code in (204, 403)
    # 위 두 번째 호출은 올바른 토큰을 덮어쓰므로 403이어야 한다.
    assert u.get("/api/auth/me").status_code == 200
    r = u.client.post(
        "/api/auth/logout",
        headers={"Origin": "http://evil.example", "X-CSRF-Token": u.csrf},
    )
    assert r.status_code == 403
    assert u.get("/api/auth/me").status_code == 200


def test_AC_003_02_revoked_session_cannot_access_protected_api(make_user):
    u = make_user()
    token = u.client.cookies.get(SESSION_COOKIE)
    csrf = u.csrf
    assert u.post("/api/auth/logout").status_code == 204
    replay = {"Cookie": f"{SESSION_COOKIE}={token}"}
    c = u.client
    assert c.get("/api/auth/me", headers=replay).status_code == 401
    assert c.get("/api/books", headers=replay).status_code == 401
    r = c.post(
        "/api/books",
        json={"title": "t", "author": "a", "total_pages": 10},
        headers={**ORIGIN, **replay, "X-CSRF-Token": csrf},
    )
    assert r.status_code == 401
    assert r.json()["detail"] == "로그인해 주세요."
    # 이미 로그아웃된 세션으로 재로그아웃도 401
    r = c.post("/api/auth/logout", headers={**ORIGIN, **replay, "X-CSRF-Token": csrf})
    assert r.status_code == 401


def test_AC_003_02_expired_session_rejected_and_not_extended(make_user):
    u = make_user()
    assert u.get("/api/books").status_code == 200
    with db.new_session() as s:
        row = s.scalar(select(AuthSession))
        before = row.expires_at
        row.expires_at = utcnow() - timedelta(seconds=1)
        s.commit()
    assert u.get("/api/auth/me").status_code == 401
    assert u.get("/api/books").status_code == 401
    assert before > utcnow() + timedelta(minutes=58)  # 조회로 연장되지 않음
