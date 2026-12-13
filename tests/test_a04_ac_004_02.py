def test_AC_004_02_new_book_defaults_pages_read_zero_and_planned(make_user):
    user = make_user()

    create_res = user.post(
        "/api/books",
        {"title": "신규 도서", "author": "홍길동", "total_pages": 320},
    )
    assert create_res.status_code == 201
    created = create_res.json()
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

    ignored_res = user.post(
        "/api/books",
        {
            "title": "상태 지정 시도 도서",
            "author": "김철수",
            "total_pages": 1,
            "pages_read": 1,
            "reading_status": "완독",
        },
    )
    assert ignored_res.status_code == 201
    ignored = ignored_res.json()
    assert ignored["pages_read"] == 0
    assert ignored["reading_status"] == "읽을 예정"
    assert user.get(f"/api/books/{ignored['id']}").json()["pages_read"] == 0
    assert user.get(f"/api/books/{ignored['id']}").json()["reading_status"] == "읽을 예정"
