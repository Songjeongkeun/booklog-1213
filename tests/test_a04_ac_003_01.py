from sqlalchemy import select

from app import db
from app.config import MSG_LOGIN_REQUIRED, SESSION_COOKIE
from app.db import AuthSession


def test_AC_003_01_logout_revokes_session_and_clears_cookie(make_user):
    u = make_user()
    token = u.client.cookies.get(SESSION_COOKIE)
    assert token

    assert u.get("/api/auth/me").status_code == 200
    with db.new_session() as s:
        session_row = s.scalar(select(AuthSession))
        assert session_row is not None
        assert session_row.revoked_at is None

    r = u.post("/api/auth/logout")
    assert r.status_code == 204
    assert r.content == b""

    set_cookie = r.headers.get("set-cookie", "").lower()
    assert f"{SESSION_COOKIE}=" in set_cookie
    assert "max-age=0" in set_cookie
    assert "path=/" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert u.client.cookies.get(SESSION_COOKIE) is None

    with db.new_session() as s:
        revoked_row = s.scalar(select(AuthSession))
        assert revoked_row is not None
        assert revoked_row.revoked_at is not None

    me_after = u.get("/api/auth/me")
    assert me_after.status_code == 401
    assert me_after.json() == {"detail": MSG_LOGIN_REQUIRED}

    replay_headers = {"Cookie": f"{SESSION_COOKIE}={token}"}
    replay_me = u.client.get("/api/auth/me", headers=replay_headers)
    assert replay_me.status_code == 401
    assert replay_me.json() == {"detail": MSG_LOGIN_REQUIRED}

    replay_books = u.client.get("/api/books", headers=replay_headers)
    assert replay_books.status_code == 401
    assert replay_books.json() == {"detail": MSG_LOGIN_REQUIRED}
