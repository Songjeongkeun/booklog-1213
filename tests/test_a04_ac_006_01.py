from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_006_01_update_book_preserves_ids_and_saves(make_user):
    user = make_user("alice01")
    created = user.create_book(title="기존 제목", author="기존 저자", total_pages=200)
    book_id = created["id"]
    owner_id = created["owner_account_id"]
    assert owner_id == user.account_id

    progress_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 100})
    assert progress_res.status_code == 200
    before_update = progress_res.json()

    update_res = user.put(
        f"/api/books/{book_id}",
        {
            "id": 99999,
            "owner_account_id": 88888,
            "pages_read": 0,
            "title": "  수정된 제목  ",
            "author": "  수정된 저자  ",
            "total_pages": 100,
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["id"] == book_id
    assert updated["owner_account_id"] == owner_id
    assert updated["title"] == "수정된 제목"
    assert updated["author"] == "수정된 저자"
    assert updated["total_pages"] == 100
    assert updated["pages_read"] == 100
    assert updated["reading_status"] == "완독"
    assert updated["updated_at"] >= before_update["updated_at"]

    with db.new_session() as session:
        row = session.scalar(select(Book).where(Book.id == book_id))
        assert row is not None
        assert row.id == book_id
        assert row.owner_account_id == owner_id
        assert row.title == "수정된 제목"
        assert row.author == "수정된 저자"
        assert row.total_pages == 100
        assert row.pages_read == 100

    detail_res = user.get(f"/api/books/{book_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == book_id
    assert detail["owner_account_id"] == owner_id
    assert detail["title"] == "수정된 제목"
    assert detail["author"] == "수정된 저자"
    assert detail["total_pages"] == 100
    assert detail["pages_read"] == 100
    assert detail["reading_status"] == "완독"
