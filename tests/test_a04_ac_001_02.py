from sqlalchemy import func, select

from app import db
from app.db import Account, AuthSession

ORIGIN = {"Origin": "http://testserver"}


def test_AC_001_02_signup_rejects_duplicate_and_invalid_input(client):
    created = client.post(
        "/api/auth/signup",
        json={"login_id": "alice01", "password": "password1"},
        headers=ORIGIN,
    )
    assert created.status_code == 201
    assert created.json()["login_id"] == "alice01"

    duplicate = client.post(
        "/api/auth/signup",
        json={"login_id": "alice01", "password": "otherpass9"},
        headers=ORIGIN,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "이미 사용 중인 아이디입니다."
    assert "set-cookie" not in duplicate.headers

    invalid_payloads = [
        {"login_id": "abc", "password": "password1"},
        {"login_id": "a" * 21, "password": "password1"},
        {"login_id": "Alice01", "password": "password1"},
        {"login_id": "alice_01", "password": "password1"},
        {"login_id": " alice01", "password": "password1"},
        {"login_id": "newuser1", "password": "short12"},
        {"login_id": "newuser1", "password": "a" * 65},
        {"login_id": "newuser1", "password": "pass word1"},
        {"login_id": "newuser1"},
        {"password": "password1"},
        {"login_id": 12345, "password": "password1"},
        {},
    ]
    for body in invalid_payloads:
        res = client.post("/api/auth/signup", json=body, headers=ORIGIN)
        assert res.status_code == 422, body
        assert res.json()["detail"] == "입력값을 확인해 주세요."
        assert "set-cookie" not in res.headers

    with db.new_session() as session:
        assert session.scalar(select(func.count()).select_from(Account)) == 1
        assert session.scalar(select(func.count()).select_from(AuthSession)) == 0
        only_account = session.scalar(select(Account))
        assert only_account is not None
        assert only_account.login_id == "alice01"
