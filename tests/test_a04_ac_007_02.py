from sqlalchemy import select

from app import db
from app.db import Book

NOT_FOUND = {"detail": "해당 도서를 찾을 수 없습니다."}


def test_AC_007_02_deleted_book_cannot_be_read_or_modified(make_user):
    user = make_user("alice01")
    created = user.create_book(title="테스트 도서", author="홍길동", total_pages=200)
    book_id = created["id"]

    progress_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 50})
    assert progress_res.status_code == 200
    assert progress_res.json()["reading_status"] == "읽는 중"

    # 삭제 취소 시 DELETE API를 호출하지 않으므로 도서와 독서 진행 정보가 그대로 유지된다.
    detail_before = user.get(f"/api/books/{book_id}")
    assert detail_before.status_code == 200
    assert detail_before.json()["title"] == "테스트 도서"
    assert detail_before.json()["pages_read"] == 50
    assert detail_before.json()["reading_status"] == "읽는 중"

    list_before = user.get("/api/books")
    assert list_before.status_code == 200
    assert [item["id"] for item in list_before.json()["items"]] == [book_id]

    # 삭제 확정 시 영구 삭제된다.
    delete_res = user.delete(f"/api/books/{book_id}")
    assert delete_res.status_code == 204
    assert delete_res.content == b""

    with db.new_session() as s:
        assert s.scalar(select(Book).where(Book.id == book_id)) is None

    list_after = user.get("/api/books")
    assert list_after.status_code == 200
    assert list_after.json() == {"items": []}

    # 삭제된 도서는 다시 조회하거나 변경할 수 없다.
    get_res = user.get(f"/api/books/{book_id}")
    assert get_res.status_code == 404
    assert get_res.json() == NOT_FOUND

    update_res = user.put(
        f"/api/books/{book_id}",
        {"title": "변경 제목", "author": "변경 저자", "total_pages": 300},
    )
    assert update_res.status_code == 404
    assert update_res.json() == NOT_FOUND

    progress_after = user.put(f"/api/books/{book_id}/progress", {"pages_read": 80})
    assert progress_after.status_code == 404
    assert progress_after.json() == NOT_FOUND

    redelete_res = user.delete(f"/api/books/{book_id}")
    assert redelete_res.status_code == 404
    assert redelete_res.json() == NOT_FOUND
