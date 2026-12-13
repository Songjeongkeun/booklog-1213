import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

NOT_FOUND = {"detail": "해당 도서를 찾을 수 없습니다."}


def boom_commit(self, *a, **k):
    raise OperationalError("stmt", {}, Exception("disk error"))


def progress(u, bid, value, **kw):
    return u.put(f"/api/books/{bid}/progress", {"pages_read": value}, **kw)


def test_AC_008_01_status_is_computed_from_pages(make_user):
    u = make_user()
    bid = u.create_book(total_pages=10)["id"]
    sequence = [
        (3, "읽는 중"),
        (10, "완독"),
        (4, "읽는 중"),  # 완독 → 읽는 중 (감소)
        (0, "읽을 예정"),
        (10, "완독"),  # 읽을 예정 → 완독
        (0, "읽을 예정"),  # 완독 → 읽을 예정
        (1, "읽는 중"),
        (9, "읽는 중"),
    ]
    for value, status in sequence:
        r = progress(u, bid, value)
        assert r.status_code == 200, (value, r.text)
        assert r.json()["pages_read"] == value
        assert r.json()["reading_status"] == status
        got = u.get(f"/api/books/{bid}").json()
        assert got["pages_read"] == value and got["reading_status"] == status


def test_AC_008_01_status_cannot_be_set_directly(make_user):
    u = make_user()
    bid = u.create_book(total_pages=10)["id"]
    r = u.put(f"/api/books/{bid}/progress", {"pages_read": 2, "reading_status": "완독"})
    assert r.status_code == 200 and r.json()["reading_status"] == "읽는 중"


def test_AC_008_01_updated_at_changes_only_when_value_changes(make_user):
    u = make_user()
    bid = u.create_book(total_pages=10)["id"]
    first = progress(u, bid, 4).json()
    same = progress(u, bid, 4).json()
    assert same["updated_at"] == first["updated_at"]
    changed = progress(u, bid, 5).json()
    assert changed["updated_at"] > first["updated_at"]


@pytest.mark.parametrize("value", [-1, 11, 3.5, "3", True, None])
def test_AC_008_02_invalid_value_keeps_existing(make_user, value):
    u = make_user()
    bid = u.create_book(total_pages=10)["id"]
    progress(u, bid, 4)
    before = u.get(f"/api/books/{bid}").json()
    r = progress(u, bid, value)
    assert r.status_code == 422
    assert r.json()["detail"] == "입력값을 확인해 주세요."
    after = u.get(f"/api/books/{bid}").json()
    assert after == before
    assert after["pages_read"] == 4 and after["reading_status"] == "읽는 중"


def test_AC_008_02_missing_value_rejected(make_user):
    u = make_user()
    bid = u.create_book(total_pages=10)["id"]
    assert u.put(f"/api/books/{bid}/progress", {}).status_code == 422
    assert u.get(f"/api/books/{bid}").json()["pages_read"] == 0


def test_AC_008_02_requires_csrf_session_and_ownership(make_user, client):
    a = make_user("alice01")
    b = make_user("bobbob1")
    bid = a.create_book(total_pages=10)["id"]
    assert progress(a, bid, 3, csrf=False).status_code == 403
    r = progress(b, bid, 3)
    assert r.status_code == 404 and r.json() == NOT_FOUND
    r = client.put(
        f"/api/books/{bid}/progress",
        json={"pages_read": 3},
        headers={"Origin": "http://testserver"},
    )
    assert r.status_code == 401
    assert a.get(f"/api/books/{bid}").json()["pages_read"] == 0


def test_AC_008_02_db_failure_keeps_existing_value(make_user, monkeypatch):
    u = make_user()
    bid = u.create_book(total_pages=10)["id"]
    progress(u, bid, 2)
    with monkeypatch.context() as m:
        m.setattr(Session, "commit", boom_commit)
        r = progress(u, bid, 7)
    assert r.status_code == 500
    assert r.json()["detail"] == "저장에 실패했습니다. 다시 시도해 주세요."
    got = u.get(f"/api/books/{bid}").json()
    assert got["pages_read"] == 2 and got["reading_status"] == "읽는 중"
