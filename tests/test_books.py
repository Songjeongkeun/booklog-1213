from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import db
from app.db import Book, utcnow

NOT_FOUND = {"detail": "해당 도서를 찾을 수 없습니다."}


def db_books():
    with db.new_session() as s:
        return s.scalars(select(Book).order_by(Book.id)).all()


def boom_commit(self, *a, **k):
    raise OperationalError("stmt", {}, Exception("disk error"))


# ---------- FEAT-004 도서 등록 ----------


def test_AC_004_01_create_book_stores_id_and_owner(make_user):
    u = make_user()
    r = u.post(
        "/api/books",
        {"title": "  클린 코드  ", "author": " 로버트 마틴 ", "total_pages": 464,
         "owner_account_id": 9999, "id": 777},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["owner_account_id"] == u.account_id  # 클라이언트 값 무시
    assert body["id"] != 777
    assert body["title"] == "클린 코드" and body["author"] == "로버트 마틴"
    assert body["total_pages"] == 464
    [row] = db_books()
    assert row.id == body["id"] and row.owner_account_id == u.account_id
    assert u.get(f"/api/books/{body['id']}").status_code == 200


def test_AC_004_01_duplicate_title_allowed_with_unique_ids(make_user):
    u = make_user()
    a = u.create_book("같은 책", "같은 저자", 10)
    b = u.create_book("같은 책", "같은 저자", 10)
    assert a["id"] != b["id"]


@pytest.mark.parametrize(
    "body",
    [
        {"title": "   ", "author": "a", "total_pages": 10},
        {"title": "t" * 101, "author": "a", "total_pages": 10},
        {"title": "t", "author": "", "total_pages": 10},
        {"title": "t", "author": "a" * 81, "total_pages": 10},
        {"title": "t", "author": "a", "total_pages": 0},
        {"title": "t", "author": "a", "total_pages": 10001},
        {"title": "t", "author": "a", "total_pages": 12.5},
        {"title": "t", "author": "a", "total_pages": "100"},
        {"title": "t", "author": "a", "total_pages": True},
        {"title": "t", "author": "a"},
        {},
    ],
)
def test_AC_004_01_invalid_input_rejected(make_user, body):
    u = make_user()
    r = u.post("/api/books", body)
    assert r.status_code == 422
    assert r.json()["detail"] == "입력값을 확인해 주세요."
    assert db_books() == []


def test_AC_004_01_requires_session_origin_and_csrf(make_user, client):
    u = make_user()
    body = {"title": "t", "author": "a", "total_pages": 10}
    assert u.post("/api/books", body, csrf=False).status_code == 403
    r = u.client.post("/api/books", json=body, headers={"Origin": "http://evil.example",
                                                         "X-CSRF-Token": u.csrf})
    assert r.status_code == 403
    r = client.post("/api/books", json=body, headers={"Origin": "http://testserver"})
    assert r.status_code == 401
    assert db_books() == []


def test_AC_004_01_db_failure_creates_no_book(make_user, monkeypatch):
    u = make_user()
    with monkeypatch.context() as m:
        m.setattr(Session, "commit", boom_commit)
        r = u.post("/api/books", {"title": "t", "author": "a", "total_pages": 10})
    assert r.status_code == 500
    assert r.json()["detail"] == "저장에 실패했습니다. 다시 시도해 주세요."
    assert db_books() == []


def test_AC_004_02_new_book_starts_unread(make_user):
    u = make_user()
    book = u.create_book(total_pages=300)
    assert book["pages_read"] == 0
    assert book["reading_status"] == "읽을 예정"
    assert u.get(f"/api/books/{book['id']}").json()["reading_status"] == "읽을 예정"


# ---------- FEAT-005 도서 조회 ----------


def test_AC_005_01_list_returns_only_own_books_sorted(make_user, app):
    a = make_user("alice01")
    b = make_user("bobbob1")
    b1 = b.create_book("bob book")
    a1 = a.create_book("first")
    a2 = a.create_book("second")
    a3 = a.create_book("third")
    ids = [x["id"] for x in a.get("/api/books").json()["items"]]
    assert ids == [a3["id"], a2["id"], a1["id"]]
    assert b1["id"] not in ids

    # 읽은 페이지 수를 바꾸면 수정 시각이 갱신되어 맨 앞으로 이동
    assert a.put(f"/api/books/{a1['id']}/progress", {"pages_read": 5}).status_code == 200
    ids = [x["id"] for x in a.get("/api/books").json()["items"]]
    assert ids[0] == a1["id"]

    # 수정 시각이 같으면 도서 ID 내림차순
    same = utcnow() + timedelta(days=1)
    with db.new_session() as s:
        for row in s.scalars(select(Book).where(Book.owner_account_id == a.account_id)):
            row.updated_at = same
        s.commit()
    ids = [x["id"] for x in a.get("/api/books").json()["items"]]
    assert ids == sorted(ids, reverse=True)
    assert set(a.get("/api/books").json()["items"][0]) == {
        "id", "title", "author", "total_pages", "pages_read", "reading_status", "updated_at"}


def test_AC_005_01_other_users_book_is_not_found_like_missing(make_user):
    a = make_user("alice01")
    b = make_user("bobbob1")
    book = a.create_book()
    other = b.get(f"/api/books/{book['id']}")
    missing = b.get("/api/books/99999")
    bad_id = b.get("/api/books/abc")
    assert other.status_code == missing.status_code == bad_id.status_code == 404
    assert other.json() == missing.json() == bad_id.json() == NOT_FOUND


def test_AC_005_01_list_requires_session(client):
    r = client.get("/api/books")
    assert r.status_code == 401
    assert r.json()["detail"] == "로그인해 주세요."


def test_AC_005_02_empty_list_is_not_an_error(make_user):
    u = make_user()
    r = u.get("/api/books")
    assert r.status_code == 200
    assert r.json() == {"items": []}


def test_AC_005_02_detail_has_all_fields(make_user):
    u = make_user()
    book = u.create_book("제목", "저자", 250)
    d = u.get(f"/api/books/{book['id']}").json()
    assert d["title"] == "제목" and d["author"] == "저자"
    assert d["total_pages"] == 250 and d["pages_read"] == 0
    assert d["reading_status"] == "읽을 예정"
    assert d["owner_account_id"] == u.account_id and d["updated_at"]


# ---------- FEAT-006 도서 정보 수정 ----------


def test_AC_006_01_update_keeps_id_and_owner(make_user):
    u = make_user()
    book = u.create_book("old", "old author", 100)
    r = u.put(
        f"/api/books/{book['id']}",
        {"title": " 새 제목 ", "author": "새 저자", "total_pages": 200,
         "owner_account_id": 9999, "pages_read": 50, "id": 5},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == book["id"] and body["owner_account_id"] == u.account_id
    assert body["title"] == "새 제목" and body["author"] == "새 저자"
    assert body["total_pages"] == 200 and body["pages_read"] == 0
    assert u.get(f"/api/books/{book['id']}").json()["title"] == "새 제목"
    assert body["updated_at"] >= book["updated_at"]


def test_AC_006_01_status_recalculated_after_update(make_user):
    u = make_user()
    book = u.create_book("t", "a", 10)
    bid = book["id"]
    u.put(f"/api/books/{bid}/progress", {"pages_read": 5})
    assert u.get(f"/api/books/{bid}").json()["reading_status"] == "읽는 중"
    r = u.put(f"/api/books/{bid}", {"title": "t", "author": "a", "total_pages": 5})
    assert r.status_code == 200 and r.json()["reading_status"] == "완독"
    r = u.put(f"/api/books/{bid}", {"title": "t", "author": "a", "total_pages": 6})
    assert r.json()["reading_status"] == "읽는 중"


@pytest.mark.parametrize(
    "body",
    [
        {"title": "", "author": "a", "total_pages": 10},
        {"title": "t", "author": "a" * 81, "total_pages": 10},
        {"title": "t", "author": "a", "total_pages": 10001},
        {"title": "t", "author": "a", "total_pages": 5.5},
        {"title": "t", "author": "a", "total_pages": 4},  # 읽은 페이지(5)보다 작음
        {"title": "t"},
    ],
)
def test_AC_006_02_invalid_update_keeps_existing(make_user, body):
    u = make_user()
    book = u.create_book("keep", "keep author", 10)
    bid = book["id"]
    u.put(f"/api/books/{bid}/progress", {"pages_read": 5})
    before = u.get(f"/api/books/{bid}").json()
    r = u.put(f"/api/books/{bid}", body)
    assert r.status_code == 422
    assert r.json()["detail"] == "입력값을 확인해 주세요."
    assert u.get(f"/api/books/{bid}").json() == before


def test_AC_006_02_update_other_users_book_is_404_before_validation(make_user):
    a = make_user("alice01")
    b = make_user("bobbob1")
    book = a.create_book("mine")
    r = b.put(f"/api/books/{book['id']}", {"title": "hack", "author": "x", "total_pages": 1})
    assert r.status_code == 404 and r.json() == NOT_FOUND
    r = b.put(f"/api/books/{book['id']}", {"title": ""})  # 잘못된 입력이어도 404
    assert r.status_code == 404
    assert a.get(f"/api/books/{book['id']}").json()["title"] == "mine"


def test_AC_006_02_update_requires_csrf_and_rolls_back_on_failure(make_user, monkeypatch):
    u = make_user()
    book = u.create_book("keep", "author", 10)
    url = f"/api/books/{book['id']}"
    payload = {"title": "changed", "author": "x", "total_pages": 20}
    assert u.put(url, payload, csrf=False).status_code == 403
    with monkeypatch.context() as m:
        m.setattr(Session, "commit", boom_commit)
        r = u.put(url, payload)
    assert r.status_code == 500
    assert r.json()["detail"] == "저장에 실패했습니다. 다시 시도해 주세요."
    assert u.get(url).json()["title"] == "keep"


# ---------- FEAT-007 도서 삭제 ----------


def test_AC_007_01_delete_removes_book_permanently(make_user):
    u = make_user()
    book = u.create_book()
    keep = u.create_book("keep")
    r = u.delete(f"/api/books/{book['id']}")
    assert r.status_code == 204 and r.content == b""
    assert [b.id for b in db_books()] == [keep["id"]]
    assert [x["id"] for x in u.get("/api/books").json()["items"]] == [keep["id"]]


def test_AC_007_01_delete_requires_csrf_and_ownership_and_rolls_back(make_user, monkeypatch):
    a = make_user("alice01")
    b = make_user("bobbob1")
    book = a.create_book()
    url = f"/api/books/{book['id']}"
    assert a.delete(url, csrf=False).status_code == 403
    r = b.delete(url)
    assert r.status_code == 404 and r.json() == NOT_FOUND
    with monkeypatch.context() as m:
        m.setattr(Session, "commit", boom_commit)
        assert a.delete(url).status_code == 500
    assert a.get(url).status_code == 200  # 도서 유지


def test_AC_007_02_cancelled_delete_keeps_data(make_user):
    # '삭제 취소'는 API를 호출하지 않으므로 아무 요청 없이도 도서가 유지된다.
    u = make_user()
    book = u.create_book()
    assert u.get(f"/api/books/{book['id']}").status_code == 200
    assert len(u.get("/api/books").json()["items"]) == 1


def test_AC_007_02_deleted_book_cannot_be_read_or_changed(make_user):
    u = make_user()
    bid = u.create_book()["id"]
    assert u.delete(f"/api/books/{bid}").status_code == 204
    url = f"/api/books/{bid}"
    assert u.get(url).status_code == 404
    assert u.put(url, {"title": "t", "author": "a", "total_pages": 5}).status_code == 404
    assert u.put(f"{url}/progress", {"pages_read": 1}).status_code == 404
    r = u.delete(url)
    assert r.status_code == 404 and r.json() == NOT_FOUND
