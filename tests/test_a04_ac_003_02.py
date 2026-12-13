from app.config import MSG_LOGIN_REQUIRED, SESSION_COOKIE

ORIGIN = "http://testserver"


def test_AC_003_02_revoked_session_cannot_access_protected_api(make_user):
    user = make_user("alice01")
    book = user.create_book("기존 도서", "저자", 120)
    book_id = book["id"]

    session_token = user.client.cookies.get(SESSION_COOKIE)
    assert session_token
    csrf_token = user.csrf
    assert csrf_token

    logout_res = user.post("/api/auth/logout")
    assert logout_res.status_code == 204

    assert user.get("/api/auth/me").status_code == 401
    assert user.get("/api/books").status_code == 401

    replay_read_headers = {"Cookie": f"{SESSION_COOKIE}={session_token}"}
    replay_write_headers = {
        "Origin": ORIGIN,
        "Cookie": f"{SESSION_COOKIE}={session_token}",
        "X-CSRF-Token": csrf_token,
    }

    read_responses = [
        user.client.get("/api/auth/me", headers=replay_read_headers),
        user.client.get("/api/books", headers=replay_read_headers),
        user.client.get(f"/api/books/{book_id}", headers=replay_read_headers),
    ]
    for res in read_responses:
        assert res.status_code == 401
        assert res.json() == {"detail": MSG_LOGIN_REQUIRED}

    write_responses = [
        user.client.post(
            "/api/books",
            json={"title": "새 도서", "author": "저자", "total_pages": 50},
            headers=replay_write_headers,
        ),
        user.client.put(
            f"/api/books/{book_id}",
            json={"title": "수정 도서", "author": "저자", "total_pages": 120},
            headers=replay_write_headers,
        ),
        user.client.put(
            f"/api/books/{book_id}/progress",
            json={"pages_read": 10},
            headers=replay_write_headers,
        ),
        user.client.delete(
            f"/api/books/{book_id}",
            headers=replay_write_headers,
        ),
        user.client.post(
            "/api/auth/logout",
            headers=replay_write_headers,
        ),
    ]
    for res in write_responses:
        assert res.status_code == 401
        assert res.json() == {"detail": MSG_LOGIN_REQUIRED}
