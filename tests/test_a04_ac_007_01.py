from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_007_01_delete_book_permanently_removes_book(make_user):
    user = make_user()
    target = user.create_book("삭제할 책", "저자 A", 120)
    keep = user.create_book("남길 책", "저자 B", 200)
    target_id = target["id"]

    progress_res = user.put(f"/api/books/{target_id}/progress", {"pages_read": 42})
    assert progress_res.status_code == 200
    assert progress_res.json()["pages_read"] == 42
    assert progress_res.json()["reading_status"] == "읽는 중"

    detail_before = user.get(f"/api/books/{target_id}")
    assert detail_before.status_code == 200
    assert detail_before.json()["pages_read"] == 42

    delete_res = user.delete(f"/api/books/{target_id}")
    assert delete_res.status_code == 204
    assert delete_res.content == b""

    detail_after = user.get(f"/api/books/{target_id}")
    assert detail_after.status_code == 404
    assert detail_after.json()["detail"] == "해당 도서를 찾을 수 없습니다."

    assert user.put(f"/api/books/{target_id}/progress", {"pages_read": 10}).status_code == 404
    assert user.delete(f"/api/books/{target_id}").status_code == 404

    list_res = user.get("/api/books")
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert [item["id"] for item in items] == [keep["id"]]

    with db.new_session() as session:
        deleted_row = session.scalar(select(Book).where(Book.id == target_id))
        assert deleted_row is None
        remaining_ids = session.scalars(select(Book.id).order_by(Book.id)).all()
        assert remaining_ids == [keep["id"]]
