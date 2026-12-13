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
from app.config import SESSION_COOKIE
from app.db import AuthSession
from app.main import create_app
from app.security import hash_token

ROOT_DIR = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ensure_static_dir() -> Path:
    frontend_dir = ROOT_DIR / "frontend"
    dist_dir = frontend_dir / "dist"
    if not (dist_dir / "index.html").is_file() and (frontend_dir / "node_modules").is_dir():
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    assert (dist_dir / "index.html").is_file(), "frontend/dist/index.html build is required"
    return dist_dir


def test_AC_003_01_logout_redirects_to_login_screen(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_static_dir()
    app = create_app(static_dir=str(static_dir))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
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
            raise RuntimeError("Test server did not start in time")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/signup")
                page.locator("#signup-id").fill("alice01")
                page.locator("#signup-pw").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.locator("#login-id").fill("alice01")
                page.locator("#login-pw").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")

                cookies_before = {c["name"]: c["value"] for c in context.cookies()}
                assert SESSION_COOKIE in cookies_before
                session_token = cookies_before[SESSION_COOKIE]

                with db.new_session() as s:
                    active_session = s.scalar(
                        select(AuthSession).where(
                            AuthSession.token_hash == hash_token(session_token)
                        )
                    )
                    assert active_session is not None
                    assert active_session.revoked_at is None

                with page.expect_response(
                    lambda res: res.url.endswith("/api/auth/logout")
                    and res.request.method == "POST"
                ) as logout_res_info:
                    page.get_by_role("button", name="로그아웃").click()

                logout_res = logout_res_info.value
                assert logout_res.status == 204

                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()

                cookies_after = {c["name"]: c["value"] for c in context.cookies()}
                assert SESSION_COOKIE not in cookies_after

                with db.new_session() as s:
                    revoked_session = s.scalar(
                        select(AuthSession).where(
                            AuthSession.token_hash == hash_token(session_token)
                        )
                    )
                    assert revoked_session is not None
                    assert revoked_session.revoked_at is not None

                replay_res = httpx.get(
                    f"{base_url}/api/auth/me",
                    cookies={SESSION_COOKIE: session_token},
                    timeout=5.0,
                )
                assert replay_res.status_code == 401

                page.goto(f"{base_url}/")
                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_text("로그인해 주세요.")).to_be_visible()
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
