from app.config import MSG_BOOK_NOT_FOUND


def test_AC_007_02_deleted_book_cannot_be_read_or_modified(make_user):
    user = make_user("alice01")
    kept_book = user.create_book(title="유지할 도서", author="저자1", total_pages=150)
    target_book = user.create_book(title="삭제할 도서", author="저자2", total_pages=200)

    # 진행 상태 기록 후 삭제 취소 상황(API 미호출 및 비정상 삭제 요청 거부)에서 데이터 유지 확인
    assert user.put(f"/api/books/{kept_book['id']}/progress", {"pages_read": 30}).status_code == 200
    assert user.delete(f"/api/books/{kept_book['id']}", csrf=False).status_code == 403

    kept_detail = user.get(f"/api/books/{kept_book['id']}")
    assert kept_detail.status_code == 200
    assert kept_detail.json()["title"] == "유지할 도서"
    assert kept_detail.json()["pages_read"] == 30
    assert {item["id"] for item in user.get("/api/books").json()["items"]} == {
        kept_book["id"],
        target_book["id"],
    }

    # 대상 도서 삭제 실행
    target_url = f"/api/books/{target_book['id']}"
    delete_res = user.delete(target_url)
    assert delete_res.status_code == 204
    assert delete_res.content == b""

    # 삭제된 도서는 목록 및 상세 조회 불가
    list_res = user.get("/api/books")
    assert list_res.status_code == 200
    assert [item["id"] for item in list_res.json()["items"]] == [kept_book["id"]]

    expected_not_found = {"detail": MSG_BOOK_NOT_FOUND}

    get_res = user.get(target_url)
    assert get_res.status_code == 404
    assert get_res.json() == expected_not_found

    # 삭제된 도서는 정보 수정, 독서 진행 변경, 재삭제 불가
    put_res = user.put(
        target_url,
        {"title": "수정 시도", "author": "새 저자", "total_pages": 250},
    )
    assert put_res.status_code == 404
    assert put_res.json() == expected_not_found

    progress_res = user.put(f"{target_url}/progress", {"pages_read": 10})
    assert progress_res.status_code == 404
    assert progress_res.json() == expected_not_found

    redelete_res = user.delete(target_url)
    assert redelete_res.status_code == 404
    assert redelete_res.json() == expected_not_found
