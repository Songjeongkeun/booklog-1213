from datetime import timedelta

from sqlalchemy import select

from app import db
from app.config import SESSION_COOKIE
from app.db import AuthSession
from app.security import hash_token


def test_AC_002_01_login_creates_server_session_and_cookie(new_user):
    user = new_user("alice01")
    signup_res = user.signup()
    assert signup_res.status_code == 201

    login_res = user.login()
    assert login_res.status_code == 200
    body = login_res.json()
    assert body["login_id"] == "alice01"
    assert isinstance(body["csrf_token"], str) and body["csrf_token"]

    set_cookie = login_res.headers.get("set-cookie", "")
    set_cookie_lower = set_cookie.lower()
    assert SESSION_COOKIE in set_cookie
    assert "httponly" in set_cookie_lower
    assert "samesite=lax" in set_cookie_lower
    assert "path=/" in set_cookie_lower
    assert "max-age=3600" in set_cookie_lower
    assert "secure" not in set_cookie_lower

    cookie_token = user.client.cookies.get(SESSION_COOKIE)
    assert cookie_token

    with db.new_session() as s:
        sessions = s.scalars(select(AuthSession)).all()
        assert len(sessions) == 1
        session = sessions[0]
        assert session.account_id == user.account_id
        assert session.token_hash == hash_token(cookie_token)
        assert session.token_hash != cookie_token
        assert session.csrf_token == body["csrf_token"]
        assert session.revoked_at is None
        assert (
            timedelta(minutes=59)
            < (session.expires_at - session.created_at)
            <= timedelta(minutes=60)
        )

    me_res = user.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json() == {"login_id": "alice01", "csrf_token": body["csrf_token"]}

    books_res = user.get("/api/books")
    assert books_res.status_code == 200
    assert books_res.json() == {"items": []}
