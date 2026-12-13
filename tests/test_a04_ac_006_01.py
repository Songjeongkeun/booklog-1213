from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_006_01_update_book_preserves_id_and_owner(make_user):
    user = make_user("alice01")
    created = user.create_book(title="기존 제목", author="기존 저자", total_pages=100)
    book_id = created["id"]

    progress_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 50})
    assert progress_res.status_code == 200
    before_updated_at = progress_res.json()["updated_at"]

    update_res = user.put(
        f"/api/books/{book_id}",
        {
            "title": "  수정된 제목  ",
            "author": "  수정된 저자  ",
            "total_pages": 50,
            "id": book_id + 999,
            "owner_account_id": user.account_id + 999,
            "pages_read": 0,
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()

    assert updated["id"] == book_id
    assert updated["owner_account_id"] == user.account_id
    assert updated["title"] == "수정된 제목"
    assert updated["author"] == "수정된 저자"
    assert updated["total_pages"] == 50
    assert updated["pages_read"] == 50
    assert updated["reading_status"] == "완독"
    assert updated["updated_at"] >= before_updated_at

    detail_res = user.get(f"/api/books/{book_id}")
    assert detail_res.status_code == 200
    assert detail_res.json() == updated

    with db.new_session() as s:
        row = s.scalar(select(Book).where(Book.id == book_id))
        assert row is not None
        assert row.id == book_id
        assert row.owner_account_id == user.account_id
        assert row.title == "수정된 제목"
        assert row.author == "수정된 저자"
        assert row.total_pages == 50
        assert row.pages_read == 50
