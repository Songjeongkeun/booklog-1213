def test_AC_004_02_new_book_initial_progress_and_status(make_user):
    user = make_user("reader01")

    res = user.post(
        "/api/books",
        {
            "title": "클린 아키텍처",
            "author": "로버트 마틴",
            "total_pages": 350,
            "pages_read": 120,
            "reading_status": "완독",
        },
    )
    assert res.status_code == 201
    created = res.json()
    assert created["pages_read"] == 0
    assert created["reading_status"] == "읽을 예정"

    detail_res = user.get(f"/api/books/{created['id']}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["pages_read"] == 0
    assert detail["reading_status"] == "읽을 예정"

    list_res = user.get("/api/books")
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == created["id"]
    assert items[0]["pages_read"] == 0
    assert items[0]["reading_status"] == "읽을 예정"
