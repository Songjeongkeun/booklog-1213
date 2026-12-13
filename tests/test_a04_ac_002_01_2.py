import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import select

from app import db
from app.config import SESSION_COOKIE, load_settings
from app.db import Account, AuthSession
from app.main import create_app


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _ensure_frontend_built() -> Path:
    static_dir = Path(load_settings().static_dir)
    if not (static_dir / "index.html").is_file():
        frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    assert (static_dir / "index.html").is_file()
    return static_dir


def test_AC_002_01_login_redirects_to_book_list_screen(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    static_dir = _ensure_frontend_built()

    db.configure()
    db.init_db()

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    fastapi_app = create_app(static_dir=str(static_dir))
    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{base_url}/health", timeout=0.5).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.05)
        else:
            raise AssertionError("서버가 시작되지 않았습니다.")

        signup_res = httpx.post(
            f"{base_url}/api/auth/signup",
            json={"login_id": "alice01", "password": "password1"},
            headers={"Origin": base_url},
            timeout=5.0,
        )
        assert signup_res.status_code == 201

        with db.new_session() as s:
            account = s.scalar(select(Account).where(Account.login_id == "alice01"))
            assert account is not None
            assert s.scalars(select(AuthSession)).all() == []

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/login", wait_until="networkidle")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")

                with page.expect_response(
                    lambda r: r.url == f"{base_url}/api/auth/login"
                    and r.request.method == "POST"
                ) as login_resp_info:
                    page.get_by_role("button", name="로그인").click()

                login_resp = login_resp_info.value
                assert login_resp.status == 200
                login_body = login_resp.json()
                assert login_body["login_id"] == "alice01"
                assert login_body["csrf_token"]

                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")
                expect(page.get_by_text("등록된 도서가 없습니다.")).to_be_visible()
                expect(page.get_by_role("button", name="도서 등록")).to_be_visible()

                cookies = context.cookies(base_url)
                session_cookie = next(
                    (c for c in cookies if c["name"] == SESSION_COOKIE), None
                )
                assert session_cookie is not None
                assert session_cookie["value"]
                assert session_cookie["httpOnly"] is True
                assert session_cookie["sameSite"] == "Lax"

                with db.new_session() as s:
                    sessions = s.scalars(select(AuthSession)).all()
                    assert len(sessions) == 1
                    auth_session = sessions[0]
                    assert auth_session.account_id == account.id
                    assert auth_session.revoked_at is None
                    assert auth_session.expires_at > auth_session.created_at
                    assert auth_session.token_hash != session_cookie["value"]
                    assert auth_session.csrf_token == login_body["csrf_token"]

                page.reload(wait_until="networkidle")
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
