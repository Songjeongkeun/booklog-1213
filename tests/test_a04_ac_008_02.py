def test_AC_008_02_update_progress_rejects_out_of_range_and_preserves_state(make_user):
    user = make_user()
    book = user.create_book(title="테스트 도서", author="테스트 저자", total_pages=100)
    book_id = book["id"]
    progress_url = f"/api/books/{book_id}/progress"
    detail_url = f"/api/books/{book_id}"

    # 초기 상태(읽을 예정, 0페이지)에서 범위 밖 값 거부 및 상태 유지
    for invalid_pages in (-1, 101):
        res = user.put(progress_url, {"pages_read": invalid_pages})
        assert res.status_code == 422
        assert res.json() == {"detail": "입력값을 확인해 주세요."}
        current = user.get(detail_url).json()
        assert current["pages_read"] == 0
        assert current["reading_status"] == "읽을 예정"
        assert current["updated_at"] == book["updated_at"]

    # 읽는 중(40페이지) 상태로 변경 후 범위 밖 값 거부 및 기존 상태 유지
    ok = user.put(progress_url, {"pages_read": 40})
    assert ok.status_code == 200
    before_reading = ok.json()
    assert before_reading["pages_read"] == 40
    assert before_reading["reading_status"] == "읽는 중"

    for invalid_pages in (-1, -50, 101, 1000):
        res = user.put(progress_url, {"pages_read": invalid_pages})
        assert res.status_code == 422
        assert res.json() == {"detail": "입력값을 확인해 주세요."}

        after = user.get(detail_url).json()
        assert after == before_reading
        assert after["pages_read"] == 40
        assert after["reading_status"] == "읽는 중"

        items = user.get("/api/books").json()["items"]
        assert len(items) == 1
        assert items[0]["pages_read"] == 40
        assert items[0]["reading_status"] == "읽는 중"

    # 완독(100페이지) 상태로 변경 후 범위 밖 값 거부 및 기존 상태 유지
    done = user.put(progress_url, {"pages_read": 100})
    assert done.status_code == 200
    before_done = done.json()
    assert before_done["pages_read"] == 100
    assert before_done["reading_status"] == "완독"

    for invalid_pages in (-1, 101):
        res = user.put(progress_url, {"pages_read": invalid_pages})
        assert res.status_code == 422
        assert res.json() == {"detail": "입력값을 확인해 주세요."}

        after_done = user.get(detail_url).json()
        assert after_done == before_done
        assert after_done["pages_read"] == 100
        assert after_done["reading_status"] == "완독"
