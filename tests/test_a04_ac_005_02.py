def test_AC_005_02_book_detail_and_empty_list_response(make_user):
    user = make_user("alice01")
    other = make_user("bobbob1")
    other.create_book("타인의 도서", "다른 저자", 120)

    empty_resp = user.get("/api/books")
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {"items": []}

    created = user.create_book("클린 코드", "로버트 마틴", 464)
    book_id = created["id"]

    detail_resp = user.get(f"/api/books/{book_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["id"] == book_id
    assert detail["owner_account_id"] == user.account_id
    assert detail["title"] == "클린 코드"
    assert detail["author"] == "로버트 마틴"
    assert detail["total_pages"] == 464
    assert detail["pages_read"] == 0
    assert detail["reading_status"] == "읽을 예정"
    assert isinstance(detail["updated_at"], str) and detail["updated_at"]

    assert (
        user.put(f"/api/books/{book_id}/progress", {"pages_read": 200}).status_code
        == 200
    )
    reading_detail = user.get(f"/api/books/{book_id}").json()
    assert reading_detail["pages_read"] == 200
    assert reading_detail["reading_status"] == "읽는 중"

    assert (
        user.put(f"/api/books/{book_id}/progress", {"pages_read": 464}).status_code
        == 200
    )
    done_detail = user.get(f"/api/books/{book_id}").json()
    assert done_detail["pages_read"] == 464
    assert done_detail["reading_status"] == "완독"
