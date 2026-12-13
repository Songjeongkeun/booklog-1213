from sqlalchemy import select

from app import db
from app.config import MSG_LOGIN_REQUIRED, SESSION_COOKIE
from app.db import AuthSession


def test_AC_003_01_logout_revokes_session_and_clears_cookie(make_user):
    user = make_user("alice01")
    session_token = user.client.cookies.get(SESSION_COOKIE)
    assert session_token
    assert user.get("/api/auth/me").status_code == 200

    response = user.post("/api/auth/logout")

    assert response.status_code == 204
    assert response.content == b""

    set_cookie = response.headers.get("set-cookie", "").lower()
    assert f"{SESSION_COOKIE}=" in set_cookie
    assert "max-age=0" in set_cookie
    assert "path=/" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    assert user.client.cookies.get(SESSION_COOKIE) is None

    with db.new_session() as s:
        row = s.scalar(select(AuthSession))
        assert row is not None
        assert row.revoked_at is not None

    me_after = user.get("/api/auth/me")
    assert me_after.status_code == 401
    assert me_after.json() == {"detail": MSG_LOGIN_REQUIRED}

    replay_headers = {"Cookie": f"{SESSION_COOKIE}={session_token}"}
    replay_me = user.client.get("/api/auth/me", headers=replay_headers)
    assert replay_me.status_code == 401
    assert replay_me.json() == {"detail": MSG_LOGIN_REQUIRED}

    replay_books = user.client.get("/api/books", headers=replay_headers)
    assert replay_books.status_code == 401
    assert replay_books.json() == {"detail": MSG_LOGIN_REQUIRED}
