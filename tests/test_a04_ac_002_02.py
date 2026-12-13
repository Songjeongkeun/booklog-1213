from sqlalchemy import func, select

from app import db
from app.config import MSG_LOGIN_FAILED, SESSION_COOKIE
from app.db import AuthSession

ORIGIN = {"Origin": "http://testserver"}


def test_AC_002_02_login_rejects_invalid_credentials(new_user, client):
    user = new_user("alice01")
    assert user.signup().status_code == 201

    wrong_pw = user.login("wrongpass1")
    assert wrong_pw.status_code == 401
    assert wrong_pw.json() == {"detail": MSG_LOGIN_FAILED}
    assert "set-cookie" not in wrong_pw.headers
    assert SESSION_COOKIE not in user.client.cookies
    assert user.get("/api/auth/me").status_code == 401
    assert user.get("/api/books").status_code == 401

    unknown_user = new_user("nobody01")
    unknown_resp = unknown_user.login("password1")
    assert unknown_resp.status_code == 401
    assert unknown_resp.json() == wrong_pw.json()
    assert "set-cookie" not in unknown_resp.headers
    assert SESSION_COOKIE not in unknown_user.client.cookies
    assert unknown_user.get("/api/auth/me").status_code == 401

    malformed_payloads = [
        {},
        {"login_id": "", "password": ""},
        {"login_id": "alice01"},
        {"password": "password1"},
        {"login_id": "alice01", "password": ""},
        {"login_id": "", "password": "password1"},
        {"login_id": 1234, "password": 5678},
    ]
    for payload in malformed_payloads:
        resp = client.post("/api/auth/login", json=payload, headers=ORIGIN)
        assert resp.status_code == 401
        assert resp.json() == {"detail": MSG_LOGIN_FAILED}
        assert "set-cookie" not in resp.headers

    with db.new_session() as session:
        session_count = session.scalar(select(func.count()).select_from(AuthSession))
        assert session_count == 0
