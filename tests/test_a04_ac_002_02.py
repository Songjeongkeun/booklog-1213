from sqlalchemy import func, select

from app import db
from app.config import MSG_LOGIN_FAILED, SESSION_COOKIE
from app.db import AuthSession

ORIGIN = {"Origin": "http://testserver"}


def _session_count() -> int:
    with db.new_session() as s:
        return s.scalar(select(func.count()).select_from(AuthSession)) or 0


def test_AC_002_02_login_rejects_invalid_credentials(new_user, client):
    user = new_user("alice01")
    assert user.signup().status_code == 201

    wrong_pw = user.login("wrongpass1")
    unknown_id = new_user("nobody01").login("password1")

    assert wrong_pw.status_code == 401
    assert unknown_id.status_code == 401
    assert wrong_pw.json() == unknown_id.json() == {"detail": MSG_LOGIN_FAILED}
    assert "set-cookie" not in wrong_pw.headers
    assert "set-cookie" not in unknown_id.headers
    assert SESSION_COOKIE not in user.client.cookies
    assert user.get("/api/auth/me").status_code == 401

    invalid_payloads = [
        {},
        {"login_id": "alice01"},
        {"password": "password1"},
        {"login_id": "", "password": ""},
        {"login_id": 1234, "password": 5678},
    ]
    for payload in invalid_payloads:
        resp = client.post("/api/auth/login", json=payload, headers=ORIGIN)
        assert resp.status_code == 401
        assert resp.json() == {"detail": MSG_LOGIN_FAILED}
        assert "set-cookie" not in resp.headers

    assert _session_count() == 0
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/books").status_code == 401
