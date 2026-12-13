from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_008_01_update_progress_computes_reading_status(make_user):
    user = make_user("reader01")
    book = user.create_book(title="테스트 도서", author="테스트 저자", total_pages=100)
    book_id = book["id"]
    assert book["pages_read"] == 0
    assert book["reading_status"] == "읽을 예정"

    transitions = [
        (1, "읽는 중"),
        (50, "읽는 중"),
        (100, "완독"),
        (40, "읽는 중"),
        (0, "읽을 예정"),
        (100, "완독"),
    ]

    for pages_read, expected_status in transitions:
        res = user.put(
            f"/api/books/{book_id}/progress",
            {"pages_read": pages_read, "reading_status": "임의상태"},
        )
        assert res.status_code == 200, res.text
        updated = res.json()
        assert updated["id"] == book_id
        assert updated["total_pages"] == 100
        assert updated["pages_read"] == pages_read
        assert updated["reading_status"] == expected_status

        detail = user.get(f"/api/books/{book_id}")
        assert detail.status_code == 200
        assert detail.json()["pages_read"] == pages_read
        assert detail.json()["reading_status"] == expected_status

        listed = user.get("/api/books")
        assert listed.status_code == 200
        items = listed.json()["items"]
        matched = [item for item in items if item["id"] == book_id]
        assert len(matched) == 1
        assert matched[0]["pages_read"] == pages_read
        assert matched[0]["reading_status"] == expected_status

        with db.new_session() as session:
            row = session.scalar(select(Book).where(Book.id == book_id))
            assert row is not None
            assert row.pages_read == pages_read

    single_page_book = user.create_book(title="단편", author="작가", total_pages=1)
    single_res = user.put(
        f"/api/books/{single_page_book['id']}/progress",
        {"pages_read": 1},
    )
    assert single_res.status_code == 200
    assert single_res.json()["pages_read"] == 1
    assert single_res.json()["reading_status"] == "완독"
