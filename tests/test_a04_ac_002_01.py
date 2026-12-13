from datetime import timedelta

from sqlalchemy import select

from app import db
from app.config import SESSION_COOKIE
from app.db import AuthSession
from app.security import hash_token


def test_AC_002_01_login_creates_server_session(new_user):
    user = new_user("alice01")
    signup_res = user.signup("password1")
    assert signup_res.status_code == 201
    assert user.get("/api/books").status_code == 401

    login_res = user.login("password1")
    assert login_res.status_code == 200
    body = login_res.json()
    assert body["login_id"] == "alice01"
    assert isinstance(body["csrf_token"], str) and body["csrf_token"]

    set_cookie = login_res.headers.get("set-cookie", "").lower()
    assert SESSION_COOKIE in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "max-age=3600" in set_cookie
    assert "secure" not in set_cookie

    session_token = user.client.cookies.get(SESSION_COOKIE)
    assert session_token

    with db.new_session() as s:
        sessions = s.scalars(select(AuthSession)).all()
        assert len(sessions) == 1
        row = sessions[0]
        assert row.account_id == user.account_id
        assert row.token_hash == hash_token(session_token)
        assert row.token_hash != session_token
        assert row.csrf_token == body["csrf_token"]
        assert row.revoked_at is None
        delta = row.expires_at - row.created_at
        assert timedelta(minutes=59) < delta <= timedelta(minutes=60)

    me_res = user.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json() == {"login_id": "alice01", "csrf_token": body["csrf_token"]}

    books_res = user.get("/api/books")
    assert books_res.status_code == 200
    assert books_res.json() == {"items": []}
