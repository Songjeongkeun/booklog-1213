import socket
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import func, select

from app import db
from app.config import SESSION_COOKIE
from app.db import Account, AuthSession
from app.main import create_app


class _BackgroundServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_AC_001_01_signup_redirects_to_login_page(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    app = create_app()
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = _BackgroundServer(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while not server.started:
            if time.monotonic() > deadline:
                raise TimeoutError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")
            time.sleep(0.05)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                context = browser.new_context()
                page = context.new_page()

                page.goto(f"{base_url}/signup")
                expect(page.get_by_role("heading", name="회원가입")).to_be_visible()

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                with page.expect_response(
                    lambda r: r.url.endswith("/api/auth/signup")
                    and r.request.method == "POST"
                ) as first_resp_info:
                    page.get_by_role("button", name="가입").click()

                first_resp = first_resp_info.value
                assert first_resp.status == 201
                first_body = first_resp.json()
                assert first_body["login_id"] == "alice01"
                assert isinstance(first_body["id"], int)

                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert all(c["name"] != SESSION_COOKIE for c in context.cookies())

                page.get_by_role("link", name="회원가입으로 이동").click()
                expect(page).to_have_url(f"{base_url}/signup")

                page.get_by_label("아이디").fill("bob0001")
                page.get_by_label("비밀번호").fill("password2")
                with page.expect_response(
                    lambda r: r.url.endswith("/api/auth/signup")
                    and r.request.method == "POST"
                ) as second_resp_info:
                    page.get_by_role("button", name="가입").click()

                second_resp = second_resp_info.value
                assert second_resp.status == 201
                second_body = second_resp.json()
                assert second_body["login_id"] == "bob0001"
                assert second_body["id"] != first_body["id"]

                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert all(c["name"] != SESSION_COOKIE for c in context.cookies())
            finally:
                browser.close()

        with db.new_session() as s:
            acc1 = s.scalar(select(Account).where(Account.login_id == "alice01"))
            acc2 = s.scalar(select(Account).where(Account.login_id == "bob0001"))
            assert acc1 is not None and acc2 is not None
            assert acc1.id != acc2.id
            assert acc1.password_hash.startswith("$argon2id$")
            assert "password1" not in acc1.password_hash
            assert s.scalar(select(func.count()).select_from(AuthSession)) == 0
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        db.get_engine().dispose()
