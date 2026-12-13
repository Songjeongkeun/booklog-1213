import socket
import threading
import time
from pathlib import Path
from urllib.request import urlopen

import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import select

from app import db
from app.config import SESSION_COOKIE, load_settings
from app.db import Account, AuthSession
from app.main import create_app
from app.security import hash_password


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_AC_002_01_login_redirects_to_book_list_page(tmp_path, monkeypatch):
    static_dir = Path(load_settings().static_dir)
    assert (static_dir / "index.html").is_file(), f"빌드된 화면 파일이 없습니다: {static_dir}"

    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    with db.new_session() as s:
        s.add(Account(login_id="alice01", password_hash=hash_password("password1")))
        s.commit()

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    app = create_app(static_dir=str(static_dir))
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                with urlopen(f"{base_url}/health", timeout=0.5) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.05)
        else:
            raise RuntimeError("테스트 서버가 시간 내에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                context = browser.new_context()
                page = context.new_page()

                page.goto(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")

                with page.expect_response(
                    lambda res: res.url.endswith("/api/auth/login")
                    and res.request.method == "POST"
                ) as login_res_info:
                    page.get_by_role("button", name="로그인").click()

                assert login_res_info.value.status == 200

                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")
                expect(page.get_by_role("button", name="도서 등록")).to_be_visible()
                expect(page.get_by_role("button", name="로그아웃")).to_be_visible()
                expect(page.get_by_text("등록된 도서가 없습니다.")).to_be_visible()

                cookies = context.cookies(base_url)
                session_cookies = [c for c in cookies if c["name"] == SESSION_COOKIE]
                assert len(session_cookies) == 1
                assert session_cookies[0]["httpOnly"] is True
                assert session_cookies[0]["sameSite"] == "Lax"

                with db.new_session() as s:
                    sessions = s.scalars(select(AuthSession)).all()
                    assert len(sessions) == 1
                    assert sessions[0].revoked_at is None
                    assert sessions[0].expires_at > sessions[0].created_at

                page.reload()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        db.get_engine().dispose()
