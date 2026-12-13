from app.config import MSG_LOGIN_REQUIRED, SESSION_COOKIE

ORIGIN = "http://testserver"


def test_AC_003_02_revoked_session_cannot_access_protected_api(make_user, client):
    user = make_user("alice01")
    book = user.create_book(title="기존 도서", author="작가", total_pages=200)
    book_id = book["id"]

    revoked_token = user.client.cookies.get(SESSION_COOKIE)
    revoked_csrf = user.csrf
    assert revoked_token
    assert revoked_csrf

    logout_res = user.post("/api/auth/logout")
    assert logout_res.status_code == 204
    assert user.get("/api/auth/me").status_code == 401

    cookie_headers = {"Cookie": f"{SESSION_COOKIE}={revoked_token}"}
    write_headers = {
        "Origin": ORIGIN,
        "Cookie": f"{SESSION_COOKIE}={revoked_token}",
        "X-CSRF-Token": revoked_csrf,
    }

    protected_reads = [
        client.get("/api/auth/me", headers=cookie_headers),
        client.get("/api/books", headers=cookie_headers),
        client.get(f"/api/books/{book_id}", headers=cookie_headers),
    ]
    for res in protected_reads:
        assert res.status_code == 401
        assert res.json() == {"detail": MSG_LOGIN_REQUIRED}

    protected_writes = [
        client.post(
            "/api/books",
            json={"title": "새 도서", "author": "새 작가", "total_pages": 100},
            headers=write_headers,
        ),
        client.put(
            f"/api/books/{book_id}",
            json={"title": "수정 도서", "author": "작가", "total_pages": 200},
            headers=write_headers,
        ),
        client.put(
            f"/api/books/{book_id}/progress",
            json={"pages_read": 50},
            headers=write_headers,
        ),
        client.delete(f"/api/books/{book_id}", headers=write_headers),
        client.post("/api/auth/logout", headers=write_headers),
    ]
    for res in protected_writes:
        assert res.status_code == 401
        assert res.json() == {"detail": MSG_LOGIN_REQUIRED}

    assert user.login().status_code == 200
    after = user.get(f"/api/books/{book_id}")
    assert after.status_code == 200
    assert after.json()["title"] == "기존 도서"
    assert after.json()["pages_read"] == 0
