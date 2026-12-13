from sqlalchemy import select

from app import db
from app.config import MSG_BOOK_NOT_FOUND
from app.db import Book


def test_AC_007_02_deleted_book_cannot_be_retrieved_or_modified(make_user):
    user = make_user()
    book = user.create_book(title="삭제 테스트 도서", author="테스트 저자", total_pages=200)
    book_id = book["id"]

    progress_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 50})
    assert progress_res.status_code == 200
    assert progress_res.json()["reading_status"] == "읽는 중"

    # 삭제 취소 시 삭제 API를 호출하지 않으므로 도서와 독서 진행 정보가 그대로 유지된다.
    before_detail = user.get(f"/api/books/{book_id}")
    assert before_detail.status_code == 200
    assert before_detail.json()["title"] == "삭제 테스트 도서"
    assert before_detail.json()["pages_read"] == 50
    assert [item["id"] for item in user.get("/api/books").json()["items"]] == [book_id]

    # 삭제 확정 시 도서와 독서 진행 정보가 영구 삭제된다.
    delete_res = user.delete(f"/api/books/{book_id}")
    assert delete_res.status_code == 204
    assert delete_res.content == b""

    expected_not_found = {"detail": MSG_BOOK_NOT_FOUND}

    # 삭제된 도서는 단건 및 목록에서 다시 조회할 수 없다.
    get_res = user.get(f"/api/books/{book_id}")
    assert get_res.status_code == 404
    assert get_res.json() == expected_not_found
    assert user.get("/api/books").json() == {"items": []}

    # 삭제된 도서는 정보 수정, 독서 진행 변경, 재삭제를 할 수 없다.
    update_res = user.put(
        f"/api/books/{book_id}",
        {"title": "변경된 제목", "author": "변경된 저자", "total_pages": 300},
    )
    assert update_res.status_code == 404
    assert update_res.json() == expected_not_found

    progress_after_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 100})
    assert progress_after_res.status_code == 404
    assert progress_after_res.json() == expected_not_found

    redelete_res = user.delete(f"/api/books/{book_id}")
    assert redelete_res.status_code == 404
    assert redelete_res.json() == expected_not_found

    with db.new_session() as session:
        assert session.scalar(select(Book).where(Book.id == book_id)) is None
