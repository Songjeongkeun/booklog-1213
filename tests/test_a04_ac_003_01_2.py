import socket
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import select

from app import db
from app.config import SESSION_COOKIE, load_settings
from app.db import AuthSession
from app.main import create_app


class _TestServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_server(base_url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=0.5)
            if r.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.05)
    raise RuntimeError(f"서버가 제한 시간 내에 시작되지 않았습니다: {base_url}")


def test_AC_003_01_logout_redirects_to_login_page(tmp_path, monkeypatch):
    static_dir = Path(load_settings().static_dir)
    assert (static_dir / "index.html").is_file(), f"빌드된 프런트엔드 파일이 없습니다: {static_dir}"

    monkeypatch.setenv("DB_PATH", str(tmp_path / "ui_test.db"))
    db.configure()
    db.init_db()

    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    fastapi_app = create_app(static_dir=str(static_dir))
    server = _TestServer(uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        _wait_for_server(base_url)

        signup_resp = httpx.post(
            f"{base_url}/api/auth/signup",
            json={"login_id": "alice01", "password": "password1"},
            headers={"Origin": base_url},
        )
        assert signup_resp.status_code == 201

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()

            try:
                page.goto(f"{base_url}/login")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인").click()

                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")
                assert any(c["name"] == SESSION_COOKIE for c in context.cookies())

                with db.new_session() as s:
                    active_sessions = s.scalars(select(AuthSession)).all()
                    assert len(active_sessions) == 1
                    assert active_sessions[0].revoked_at is None

                with page.expect_response(
                    lambda r: r.url == f"{base_url}/api/auth/logout" and r.request.method == "POST"
                ) as logout_resp_info:
                    page.get_by_role("button", name="로그아웃").click()

                assert logout_resp_info.value.status == 204
                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()

                assert not any(c["name"] == SESSION_COOKIE for c in context.cookies())

                with db.new_session() as s:
                    sessions = s.scalars(select(AuthSession)).all()
                    assert len(sessions) == 1
                    assert sessions[0].revoked_at is not None

                page.goto(f"{base_url}/")
                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_text("로그인해 주세요.")).to_be_visible()
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
