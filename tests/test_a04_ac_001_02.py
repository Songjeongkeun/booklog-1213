from sqlalchemy import func, select

from app import db
from app.db import Account, AuthSession

ORIGIN = {"Origin": "http://testserver"}


def test_AC_001_02_signup_rejects_duplicate_and_invalid_input(client, new_user):
    def count_accounts() -> int:
        with db.new_session() as session:
            return session.scalar(select(func.count()).select_from(Account))

    def count_sessions() -> int:
        with db.new_session() as session:
            return session.scalar(select(func.count()).select_from(AuthSession))

    invalid_payloads = [
        {"login_id": "abc", "password": "password1"},
        {"login_id": "a" * 21, "password": "password1"},
        {"login_id": "Alice01", "password": "password1"},
        {"login_id": "alice_01", "password": "password1"},
        {"login_id": " alice01", "password": "password1"},
        {"login_id": "alice01", "password": "short12"},
        {"login_id": "alice01", "password": "a" * 65},
        {"login_id": "alice01", "password": "pass word1"},
        {"login_id": "alice01"},
        {"password": "password1"},
        {},
        {"login_id": 12345, "password": "password1"},
        {"login_id": "alice01", "password": 12345678},
    ]
    for payload in invalid_payloads:
        res = client.post("/api/auth/signup", json=payload, headers=ORIGIN)
        assert res.status_code == 422, payload
        assert res.json() == {"detail": "입력값을 확인해 주세요."}
        assert "set-cookie" not in res.headers
    assert count_accounts() == 0

    first = new_user("alice01").signup("password1")
    assert first.status_code == 201
    assert count_accounts() == 1

    duplicate = new_user("alice01").signup("otherpass9")
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "이미 사용 중인 아이디입니다."}
    assert "set-cookie" not in duplicate.headers
    assert count_accounts() == 1
    assert count_sessions() == 0
