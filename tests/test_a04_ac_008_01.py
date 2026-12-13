def test_AC_008_01_update_progress_saves_valid_pages_and_computes_status(make_user):
    user = make_user("reader01")
    book = user.create_book(title="테스트 도서", author="테스트 저자", total_pages=100)
    book_id = book["id"]

    assert book["pages_read"] == 0
    assert book["reading_status"] == "읽을 예정"

    transitions = [
        (1, "읽는 중"),
        (50, "읽는 중"),
        (100, "완독"),
        (40, "읽는 중"),
        (0, "읽을 예정"),
        (100, "완독"),
        (0, "읽을 예정"),
    ]

    for pages_read, expected_status in transitions:
        res = user.put(f"/api/books/{book_id}/progress", {"pages_read": pages_read})
        assert res.status_code == 200
        body = res.json()
        assert body["id"] == book_id
        assert body["pages_read"] == pages_read
        assert body["reading_status"] == expected_status

        detail = user.get(f"/api/books/{book_id}")
        assert detail.status_code == 200
        assert detail.json()["pages_read"] == pages_read
        assert detail.json()["reading_status"] == expected_status

        listed = user.get("/api/books")
        assert listed.status_code == 200
        items = [item for item in listed.json()["items"] if item["id"] == book_id]
        assert len(items) == 1
        assert items[0]["pages_read"] == pages_read
        assert items[0]["reading_status"] == expected_status

    ignored_status_res = user.put(
        f"/api/books/{book_id}/progress",
        {"pages_read": 25, "reading_status": "완독"},
    )
    assert ignored_status_res.status_code == 200
    assert ignored_status_res.json()["pages_read"] == 25
    assert ignored_status_res.json()["reading_status"] == "읽는 중"

    one_page_book = user.create_book(title="단권", author="저자", total_pages=1)
    one_page_id = one_page_book["id"]
    done_res = user.put(f"/api/books/{one_page_id}/progress", {"pages_read": 1})
    assert done_res.status_code == 200
    assert done_res.json()["pages_read"] == 1
    assert done_res.json()["reading_status"] == "완독"
    reset_res = user.put(f"/api/books/{one_page_id}/progress", {"pages_read": 0})
    assert reset_res.status_code == 200
    assert reset_res.json()["pages_read"] == 0
    assert reset_res.json()["reading_status"] == "읽을 예정"
