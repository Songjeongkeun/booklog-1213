from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_007_01_delete_book_permanently_removes_book_and_progress(make_user):
    user = make_user("alice01")
    target = user.create_book(title="삭제할 책", author="저자1", total_pages=100)
    keep = user.create_book(title="남길 책", author="저자2", total_pages=200)

    progress_res = user.put(
        f"/api/books/{target['id']}/progress",
        {"pages_read": 45},
    )
    assert progress_res.status_code == 200
    assert progress_res.json()["pages_read"] == 45
    assert progress_res.json()["reading_status"] == "읽는 중"

    delete_res = user.delete(f"/api/books/{target['id']}")
    assert delete_res.status_code == 204
    assert delete_res.content == b""

    with db.new_session() as session:
        deleted_row = session.scalar(select(Book).where(Book.id == target["id"]))
        assert deleted_row is None
        remaining_ids = session.scalars(select(Book.id)).all()
        assert remaining_ids == [keep["id"]]

    list_res = user.get("/api/books")
    assert list_res.status_code == 200
    assert [item["id"] for item in list_res.json()["items"]] == [keep["id"]]

    not_found = {"detail": "해당 도서를 찾을 수 없습니다."}
    get_res = user.get(f"/api/books/{target['id']}")
    assert get_res.status_code == 404
    assert get_res.json() == not_found

    put_progress_res = user.put(
        f"/api/books/{target['id']}/progress",
        {"pages_read": 10},
    )
    assert put_progress_res.status_code == 404
    assert put_progress_res.json() == not_found

    redelete_res = user.delete(f"/api/books/{target['id']}")
    assert redelete_res.status_code == 404
    assert redelete_res.json() == not_found
