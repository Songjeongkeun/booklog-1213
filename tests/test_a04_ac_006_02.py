from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_006_02_update_book_rejects_invalid_total_pages_and_range(make_user):
    user = make_user("alice01")
    created = user.create_book(title="기존 제목", author="기존 저자", total_pages=200)
    book_id = created["id"]

    progress_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 50})
    assert progress_res.status_code == 200

    before = user.get(f"/api/books/{book_id}").json()
    assert before["pages_read"] == 50
    assert before["reading_status"] == "읽는 중"

    invalid_payloads = [
        {"title": "변경 제목", "author": "변경 저자", "total_pages": 49},
        {"title": "변경 제목", "author": "변경 저자", "total_pages": 1},
        {"title": "변경 제목", "author": "변경 저자", "total_pages": 0},
        {"title": "변경 제목", "author": "변경 저자", "total_pages": -1},
        {"title": "변경 제목", "author": "변경 저자", "total_pages": 10001},
        {"title": "변경 제목", "author": "변경 저자", "total_pages": 100.5},
        {"title": "변경 제목", "author": "변경 저자", "total_pages": "100"},
        {"title": "변경 제목", "author": "변경 저자", "total_pages": True},
        {"title": "", "author": "변경 저자", "total_pages": 200},
        {"title": "   ", "author": "변경 저자", "total_pages": 200},
        {"title": "제" * 101, "author": "변경 저자", "total_pages": 200},
        {"title": "변경 제목", "author": "", "total_pages": 200},
        {"title": "변경 제목", "author": "   ", "total_pages": 200},
        {"title": "변경 제목", "author": "저" * 81, "total_pages": 200},
        {"title": "변경 제목", "author": "변경 저자"},
    ]

    for payload in invalid_payloads:
        res = user.put(f"/api/books/{book_id}", payload)
        assert res.status_code == 422, payload
        assert res.json() == {"detail": "입력값을 확인해 주세요."}, payload

        after = user.get(f"/api/books/{book_id}").json()
        assert after == before, payload

    with db.new_session() as s:
        row = s.scalar(select(Book).where(Book.id == book_id))
        assert row is not None
        assert row.title == "기존 제목"
        assert row.author == "기존 저자"
        assert row.total_pages == 200
        assert row.pages_read == 50
