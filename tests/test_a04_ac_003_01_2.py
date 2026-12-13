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
from app.db import AuthSession
from app.main import create_app


class _BackgroundServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _ensure_static_dir() -> Path:
    static_dir = Path(load_settings().static_dir)
    if not (static_dir / "index.html").is_file():
        frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return static_dir


def test_AC_003_01_logout_redirects_to_login(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_static_dir()
    fastapi_app = create_app(static_dir=str(static_dir))
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    server = _BackgroundServer(
        uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    )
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
            raise RuntimeError("테스트 서버가 시작되지 않았습니다.")

        signup_res = httpx.post(
            f"{base_url}/api/auth/signup",
            json={"login_id": "alice01", "password": "password1"},
            headers={"Origin": base_url},
            timeout=5.0,
        )
        assert signup_res.status_code == 201

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/login")
                page.locator("#login-id").fill("alice01")
                page.locator("#login-pw").fill("password1")
                page.get_by_role("button", name="로그인").click()

                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")

                cookies_before = {c["name"]: c for c in context.cookies()}
                assert SESSION_COOKIE in cookies_before

                with db.new_session() as s:
                    session_row = s.scalar(select(AuthSession))
                    assert session_row is not None
                    assert session_row.revoked_at is None
                    session_id = session_row.id

                with page.expect_response(
                    lambda res: res.url.endswith("/api/auth/logout")
                    and res.request.method == "POST"
                ) as logout_resp_info:
                    page.get_by_role("button", name="로그아웃").click()

                assert logout_resp_info.value.status == 204
                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()

                cookies_after = {c["name"]: c for c in context.cookies()}
                assert SESSION_COOKIE not in cookies_after

                with db.new_session() as s:
                    revoked_row = s.scalar(
                        select(AuthSession).where(AuthSession.id == session_id)
                    )
                    assert revoked_row is not None
                    assert revoked_row.revoked_at is not None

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
