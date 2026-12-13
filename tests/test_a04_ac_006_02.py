def test_AC_006_02_update_book_rejects_invalid_range_and_keeps_data(make_user):
    user = make_user("alice01")
    created = user.create_book(title="원래 제목", author="원래 저자", total_pages=100)
    book_id = created["id"]

    progress_res = user.put(f"/api/books/{book_id}/progress", {"pages_read": 40})
    assert progress_res.status_code == 200

    before_res = user.get(f"/api/books/{book_id}")
    assert before_res.status_code == 200
    before = before_res.json()
    assert before["pages_read"] == 40
    assert before["reading_status"] == "읽는 중"

    invalid_payloads = [
        {"title": "새 제목", "author": "새 저자", "total_pages": 39},
        {"title": "새 제목", "author": "새 저자", "total_pages": 0},
        {"title": "새 제목", "author": "새 저자", "total_pages": -1},
        {"title": "새 제목", "author": "새 저자", "total_pages": 10001},
        {"title": "새 제목", "author": "새 저자", "total_pages": 50.5},
        {"title": "새 제목", "author": "새 저자", "total_pages": "50"},
        {"title": "새 제목", "author": "새 저자", "total_pages": True},
        {"title": "", "author": "새 저자", "total_pages": 100},
        {"title": "   ", "author": "새 저자", "total_pages": 100},
        {"title": "가" * 101, "author": "새 저자", "total_pages": 100},
        {"title": "새 제목", "author": "", "total_pages": 100},
        {"title": "새 제목", "author": "   ", "total_pages": 100},
        {"title": "새 제목", "author": "나" * 81, "total_pages": 100},
        {"title": "새 제목", "author": "새 저자"},
    ]

    for payload in invalid_payloads:
        res = user.put(f"/api/books/{book_id}", payload)
        assert res.status_code == 422
        assert res.json() == {"detail": "입력값을 확인해 주세요."}

        after_res = user.get(f"/api/books/{book_id}")
        assert after_res.status_code == 200
        assert after_res.json() == before

    list_res = user.get("/api/books")
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert len(items) == 1
    assert items[0]["title"] == "원래 제목"
    assert items[0]["author"] == "원래 저자"
    assert items[0]["total_pages"] == 100
    assert items[0]["pages_read"] == 40
    assert items[0]["reading_status"] == "읽는 중"
    assert items[0]["updated_at"] == before["updated_at"]
