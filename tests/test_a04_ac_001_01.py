from sqlalchemy import func, select

from app import db
from app.db import Account, AuthSession


def test_AC_001_01_signup_creates_unique_account(new_user):
    user_a = new_user("alice01")
    user_b = new_user("bob0001")

    res_a = user_a.signup("ValidPass1")
    res_b = user_b.signup("ValidPass2")

    assert res_a.status_code == 201
    assert res_b.status_code == 201

    body_a = res_a.json()
    body_b = res_b.json()
    assert set(body_a.keys()) == {"id", "login_id"}
    assert set(body_b.keys()) == {"id", "login_id"}
    assert isinstance(body_a["id"], int)
    assert isinstance(body_b["id"], int)
    assert body_a["id"] != body_b["id"]
    assert body_a["login_id"] == "alice01"
    assert body_b["login_id"] == "bob0001"

    assert "set-cookie" not in res_a.headers
    assert "set-cookie" not in res_b.headers
    assert user_a.get("/api/auth/me").status_code == 401
    assert user_b.get("/api/auth/me").status_code == 401

    with db.new_session() as s:
        account_count = s.scalar(select(func.count()).select_from(Account))
        session_count = s.scalar(select(func.count()).select_from(AuthSession))
        acc_a = s.scalar(select(Account).where(Account.login_id == "alice01"))
        acc_b = s.scalar(select(Account).where(Account.login_id == "bob0001"))

    assert account_count == 2
    assert session_count == 0
    assert acc_a is not None and acc_b is not None
    assert acc_a.id == body_a["id"] and acc_b.id == body_b["id"]
    assert acc_a.password_hash.startswith("$argon2id$")
    assert "ValidPass1" not in acc_a.password_hash

    login_res = user_a.login("ValidPass1")
    assert login_res.status_code == 200
    assert login_res.json()["login_id"] == "alice01"
