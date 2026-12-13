from app.config import MSG_LOGIN_REQUIRED, SESSION_COOKIE

ORIGIN = {"Origin": "http://testserver"}


def test_AC_003_02_revoked_session_cannot_access_protected_api(make_user, client):
    user = make_user("alice01")
    book = user.create_book(title="테스트 도서", author="테스터", total_pages=120)
    book_id = book["id"]

    revoked_token = user.client.cookies.get(SESSION_COOKIE)
    revoked_csrf = user.csrf
    assert revoked_token and revoked_csrf

    logout_res = user.post("/api/auth/logout")
    assert logout_res.status_code == 204

    # 로그아웃된 클라이언트 자체로도 보호된 API 접근 불가
    assert user.get("/api/auth/me").status_code == 401
    assert user.get("/api/books").status_code == 401

    # 종료(무효화)된 세션 토큰과 CSRF 토큰을 재사용해도 모든 보호된 API에서 401 거부
    replay_cookie = {"Cookie": f"{SESSION_COOKIE}={revoked_token}"}
    replay_write_headers = {**ORIGIN, **replay_cookie, "X-CSRF-Token": revoked_csrf}

    for path in ("/api/auth/me", "/api/books", f"/api/books/{book_id}"):
        res = client.get(path, headers=replay_cookie)
        assert res.status_code == 401
        assert res.json()["detail"] == MSG_LOGIN_REQUIRED

    res_create = client.post(
        "/api/books",
        json={"title": "새 책", "author": "작가", "total_pages": 200},
        headers=replay_write_headers,
    )
    assert res_create.status_code == 401
    assert res_create.json()["detail"] == MSG_LOGIN_REQUIRED

    res_update = client.put(
        f"/api/books/{book_id}",
        json={"title": "수정 제목", "author": "수정 작가", "total_pages": 150},
        headers=replay_write_headers,
    )
    assert res_update.status_code == 401
    assert res_update.json()["detail"] == MSG_LOGIN_REQUIRED

    res_progress = client.put(
        f"/api/books/{book_id}/progress",
        json={"pages_read": 30},
        headers=replay_write_headers,
    )
    assert res_progress.status_code == 401
    assert res_progress.json()["detail"] == MSG_LOGIN_REQUIRED

    res_delete = client.delete(
        f"/api/books/{book_id}",
        headers=replay_write_headers,
    )
    assert res_delete.status_code == 401
    assert res_delete.json()["detail"] == MSG_LOGIN_REQUIRED

    res_relogout = client.post(
        "/api/auth/logout",
        headers=replay_write_headers,
    )
    assert res_relogout.status_code == 401
    assert res_relogout.json()["detail"] == MSG_LOGIN_REQUIRED
