from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_007_01_delete_book_permanently(make_user):
    user = make_user()
    target = user.create_book(title="삭제할 책", author="저자A", total_pages=200)
    keep = user.create_book(title="남길 책", author="저자B", total_pages=150)
    target_id = target["id"]
    keep_id = keep["id"]

    progress_res = user.put(f"/api/books/{target_id}/progress", {"pages_read": 75})
    assert progress_res.status_code == 200
    assert progress_res.json()["pages_read"] == 75
    assert progress_res.json()["reading_status"] == "읽는 중"

    detail_res = user.get(f"/api/books/{target_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["pages_read"] == 75

    delete_res = user.delete(f"/api/books/{target_id}")
    assert delete_res.status_code == 204
    assert delete_res.content == b""

    with db.new_session() as session:
        deleted_row = session.scalar(select(Book).where(Book.id == target_id))
        kept_row = session.scalar(select(Book).where(Book.id == keep_id))
        assert deleted_row is None
        assert kept_row is not None

    after_detail = user.get(f"/api/books/{target_id}")
    assert after_detail.status_code == 404
    assert after_detail.json() == {"detail": "해당 도서를 찾을 수 없습니다."}

    after_progress = user.put(f"/api/books/{target_id}/progress", {"pages_read": 10})
    assert after_progress.status_code == 404

    after_delete = user.delete(f"/api/books/{target_id}")
    assert after_delete.status_code == 404

    list_res = user.get("/api/books")
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert [item["id"] for item in items] == [keep_id]
