def test_AC_008_02_update_progress_rejects_out_of_range_and_keeps_state(make_user):
    user = make_user()
    book = user.create_book(title="테스트 도서", author="테스트 저자", total_pages=10)
    book_id = book["id"]

    initial = user.put(f"/api/books/{book_id}/progress", {"pages_read": 4})
    assert initial.status_code == 200
    before = user.get(f"/api/books/{book_id}").json()
    assert before["pages_read"] == 4
    assert before["reading_status"] == "읽는 중"

    for out_of_range in (-1, -100, 11, 50):
        res = user.put(f"/api/books/{book_id}/progress", {"pages_read": out_of_range})
        assert res.status_code == 422
        assert res.json() == {"detail": "입력값을 확인해 주세요."}

        after = user.get(f"/api/books/{book_id}").json()
        assert after == before
        assert after["pages_read"] == 4
        assert after["reading_status"] == "읽는 중"

    items = user.get("/api/books").json()["items"]
    assert len(items) == 1
    assert items[0]["pages_read"] == 4
    assert items[0]["reading_status"] == "읽는 중"
