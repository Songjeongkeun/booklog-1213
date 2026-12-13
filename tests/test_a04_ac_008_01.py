from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_008_01_update_progress_saves_pages_and_computes_status(make_user):
    user = make_user("reader01")
    created = user.create_book(title="독서 기록 테스트", author="작가", total_pages=100)
    book_id = created["id"]

    assert created["pages_read"] == 0
    assert created["reading_status"] == "읽을 예정"

    transitions = [
        (1, "읽는 중"),
        (50, "읽는 중"),
        (100, "완독"),
        (40, "읽는 중"),
        (0, "읽을 예정"),
        (100, "완독"),
        (0, "읽을 예정"),
    ]

    for pages_read, expected_status in transitions:
        res = user.put(
            f"/api/books/{book_id}/progress",
            {"pages_read": pages_read},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["id"] == book_id
        assert body["total_pages"] == 100
        assert body["pages_read"] == pages_read
        assert body["reading_status"] == expected_status

        detail = user.get(f"/api/books/{book_id}")
        assert detail.status_code == 200
        assert detail.json()["pages_read"] == pages_read
        assert detail.json()["reading_status"] == expected_status

        listed = user.get("/api/books")
        assert listed.status_code == 200
        items = [item for item in listed.json()["items"] if item["id"] == book_id]
        assert len(items) == 1
        assert items[0]["pages_read"] == pages_read
        assert items[0]["reading_status"] == expected_status

        with db.new_session() as s:
            row = s.scalar(select(Book).where(Book.id == book_id))
            assert row is not None
            assert row.pages_read == pages_read

    ignored_status_res = user.put(
        f"/api/books/{book_id}/progress",
        {"pages_read": 25, "reading_status": "완독"},
    )
    assert ignored_status_res.status_code == 200
    assert ignored_status_res.json()["pages_read"] == 25
    assert ignored_status_res.json()["reading_status"] == "읽는 중"
    assert user.get(f"/api/books/{book_id}").json()["reading_status"] == "읽는 중"
