from sqlalchemy import func, select

from app import db
from app.config import SESSION_COOKIE
from app.db import Account, AuthSession


def test_AC_001_01_signup_creates_unique_account_without_session(new_user):
    user_a = new_user("alice01")
    user_b = new_user("bob0001")

    res_a = user_a.signup("password1")
    res_b = user_b.signup("password2")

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
    assert "password" not in body_a
    assert "password_hash" not in body_a

    # 가입만으로는 세션이나 인증 쿠키가 발급되지 않는다.
    assert "set-cookie" not in {k.lower() for k in res_a.headers.keys()}
    assert "set-cookie" not in {k.lower() for k in res_b.headers.keys()}
    assert SESSION_COOKIE not in user_a.client.cookies
    assert SESSION_COOKIE not in user_b.client.cookies

    me_res = user_a.get("/api/auth/me")
    assert me_res.status_code == 401
    assert me_res.json()["detail"] == "로그인해 주세요."

    with db.new_session() as session:
        account_count = session.scalar(select(func.count()).select_from(Account))
        session_count = session.scalar(select(func.count()).select_from(AuthSession))
        acc_a = session.scalar(select(Account).where(Account.login_id == "alice01"))
        acc_b = session.scalar(select(Account).where(Account.login_id == "bob0001"))

        assert account_count == 2
        assert session_count == 0
        assert acc_a is not None and acc_b is not None
        assert acc_a.id != acc_b.id
        assert acc_a.password_hash.startswith("$argon2id$")
        assert "password1" not in acc_a.password_hash

    # 생성된 계정으로 이후 로그인할 수 있다.
    login_res = user_a.login("password1")
    assert login_res.status_code == 200
    assert login_res.json()["login_id"] == "alice01"
    assert user_a.get("/api/auth/me").status_code == 200
