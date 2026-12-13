def test_AC_008_02_reject_out_of_range_progress_and_preserve_state(make_user):
    user = make_user()
    book = user.create_book(title="범위 테스트 도서", author="테스트 저자", total_pages=100)
    book_id = book["id"]

    init_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 42})
    assert init_res.status_code == 200
    before = user.get(f"/api/books/{book_id}").json()
    assert before["pages_read"] == 42
    assert before["reading_status"] == "읽는 중"

    for invalid_pages in (-1, -100, 101, 9999):
        res = user.put(
            f"/api/books/{book_id}/progress",
            {"pages_read": invalid_pages},
        )
        assert res.status_code == 422
        assert res.json() == {"detail": "입력값을 확인해 주세요."}

        after = user.get(f"/api/books/{book_id}").json()
        assert after == before
        assert after["pages_read"] == 42
        assert after["reading_status"] == "읽는 중"
        assert after["updated_at"] == before["updated_at"]

    items = user.get("/api/books").json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == book_id
    assert items[0]["pages_read"] == 42
    assert items[0]["reading_status"] == "읽는 중"
