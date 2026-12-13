from sqlalchemy import func, select

from app import db
from app.config import MSG_DUPLICATE_ID, MSG_INVALID
from app.db import Account, AuthSession

ORIGIN = {"Origin": "http://testserver"}


def _count(model) -> int:
    with db.new_session() as s:
        return s.scalar(select(func.count()).select_from(model))


def test_AC_001_02_signup_rejects_duplicate_and_invalid_input(client):
    first = client.post(
        "/api/auth/signup",
        json={"login_id": "alice01", "password": "password1"},
        headers=ORIGIN,
    )
    assert first.status_code == 201
    assert _count(Account) == 1

    # 이미 등록된 아이디로 가입 시도 -> 409 거부, 계정 추가 생성 없음
    dup = client.post(
        "/api/auth/signup",
        json={"login_id": "alice01", "password": "otherpass9"},
        headers=ORIGIN,
    )
    assert dup.status_code == 409
    assert dup.json() == {"detail": MSG_DUPLICATE_ID}
    assert "set-cookie" not in dup.headers
    assert _count(Account) == 1

    # 기존 계정의 비밀번호가 덮어써지지 않았는지 확인
    assert (
        client.post(
            "/api/auth/login",
            json={"login_id": "alice01", "password": "otherpass9"},
            headers=ORIGIN,
        ).status_code
        == 401
    )

    # 유효하지 않은 입력값들 -> 422 거부, 계정 미생성
    invalid_payloads = [
        {"login_id": "abc", "password": "password1"},
        {"login_id": "a" * 21, "password": "password1"},
        {"login_id": "Alice01", "password": "password1"},
        {"login_id": "alice_01", "password": "password1"},
        {"login_id": " alice01", "password": "password1"},
        {"login_id": "bob0001", "password": "short12"},
        {"login_id": "bob0001", "password": "a" * 65},
        {"login_id": "bob0001", "password": "pass word1"},
        {"login_id": "bob0001", "password": "password1 "},
        {"login_id": 12345, "password": "password1"},
        {"login_id": "bob0001", "password": 12345678},
        {"login_id": "bob0001"},
        {"password": "password1"},
        {},
    ]

    for payload in invalid_payloads:
        resp = client.post("/api/auth/signup", json=payload, headers=ORIGIN)
        assert resp.status_code == 422, payload
        assert resp.json() == {"detail": MSG_INVALID}, payload
        assert "set-cookie" not in resp.headers

    assert _count(Account) == 1
    assert _count(AuthSession) == 0
    with db.new_session() as s:
        ids = s.scalars(select(Account.login_id)).all()
        assert ids == ["alice01"]
