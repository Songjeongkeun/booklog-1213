from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_006_01_update_book_preserves_id_and_owner_and_saves_changes(make_user):
    owner = make_user("alice01")
    other = make_user("bob0001")

    created = owner.create_book(title="기존 제목", author="기존 저자", total_pages=200)
    book_id = created["id"]

    progress_res = owner.put(f"/api/books/{book_id}/progress", {"pages_read": 120})
    assert progress_res.status_code == 200
    before = progress_res.json()

    update_res = owner.put(
        f"/api/books/{book_id}",
        {
            "id": book_id + 999,
            "owner_account_id": other.account_id,
            "pages_read": 0,
            "title": "  수정된 제목  ",
            "author": "  수정된 저자  ",
            "total_pages": 120,
        },
    )
    assert update_res.status_code == 200

    updated = update_res.json()
    assert updated["id"] == book_id
    assert updated["owner_account_id"] == owner.account_id
    assert updated["title"] == "수정된 제목"
    assert updated["author"] == "수정된 저자"
    assert updated["total_pages"] == 120
    assert updated["pages_read"] == 120
    assert updated["reading_status"] == "완독"
    assert updated["updated_at"] >= before["updated_at"]

    detail_res = owner.get(f"/api/books/{book_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == book_id
    assert detail["owner_account_id"] == owner.account_id
    assert detail["title"] == "수정된 제목"
    assert detail["author"] == "수정된 저자"
    assert detail["total_pages"] == 120
    assert detail["pages_read"] == 120
    assert detail["reading_status"] == "완독"
    assert detail["updated_at"] == updated["updated_at"]

    with db.new_session() as session:
        row = session.scalar(select(Book).where(Book.id == book_id))
        assert row is not None
        assert row.id == book_id
        assert row.owner_account_id == owner.account_id
        assert row.title == "수정된 제목"
        assert row.author == "수정된 저자"
        assert row.total_pages == 120
        assert row.pages_read == 120
