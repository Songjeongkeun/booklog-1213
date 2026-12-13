import os
import socket
import subprocess
import threading
import time
import uuid
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import func, select

from app import db
from app.config import ROOT_DIR, SESSION_COOKIE, load_settings
from app.db import Account, AuthSession
from app.main import create_app


class _TestServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_for_health(base_url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise AssertionError(f"서버가 기동되지 않았습니다: {base_url}")


def _is_healthy(base_url: str) -> bool:
    try:
        return httpx.get(f"{base_url}/health", timeout=1.0).status_code == 200
    except httpx.HTTPError:
        return False


def test_AC_001_01_signup_redirects_to_login(tmp_path, monkeypatch):
    suffix = uuid.uuid4().hex[:8]
    login_id_1 = f"usera{suffix}"
    login_id_2 = f"userb{suffix}"
    password_1 = "password1"
    password_2 = "password2"

    env_url = os.environ.get("BASE_URL")
    static_dir = Path(load_settings().static_dir)
    has_static = (static_dir / "index.html").is_file()

    if not env_url and not has_static and (ROOT_DIR / "frontend" / "node_modules").exists():
        subprocess.run(["npm", "run", "build"], cwd=ROOT_DIR / "frontend", check=True)
        has_static = (static_dir / "index.html").is_file()

    server = None
    thread = None
    local_server = False

    if env_url:
        base_url = env_url.rstrip("/")
    elif has_static:
        local_server = True
        monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
        db.configure()
        db.init_db()
        app = create_app(static_dir=str(static_dir))
        port = _find_free_port()
        base_url = f"http://127.0.0.1:{port}"
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
        server = _TestServer(config)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        _wait_for_health(base_url)
    elif _is_healthy("http://localhost:8080"):
        base_url = "http://localhost:8080"
    else:
        raise AssertionError("빌드된 프론트엔드(frontend/dist) 또는 실행 중인 서버가 필요합니다.")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/signup")
                expect(page.get_by_role("heading", name="회원가입")).to_be_visible()

                page.locator("#signup-id").fill(login_id_1)
                page.locator("#signup-pw").fill(password_1)
                with page.expect_response(
                    lambda r: r.url.endswith("/api/auth/signup") and r.request.method == "POST"
                ) as resp_info_1:
                    page.get_by_role("button", name="가입").click()

                resp_1 = resp_info_1.value
                assert resp_1.status == 201
                body_1 = resp_1.json()
                assert body_1["login_id"] == login_id_1
                assert isinstance(body_1["id"], int)
                assert "password" not in body_1
                assert "password_hash" not in body_1

                page.wait_for_url("**/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert not any(c["name"] == SESSION_COOKIE for c in context.cookies())

                page.goto(f"{base_url}/signup")
                expect(page.get_by_role("heading", name="회원가입")).to_be_visible()

                page.locator("#signup-id").fill(login_id_2)
                page.locator("#signup-pw").fill(password_2)
                with page.expect_response(
                    lambda r: r.url.endswith("/api/auth/signup") and r.request.method == "POST"
                ) as resp_info_2:
                    page.get_by_role("button", name="가입").click()

                resp_2 = resp_info_2.value
                assert resp_2.status == 201
                body_2 = resp_2.json()
                assert body_2["login_id"] == login_id_2
                assert body_2["id"] != body_1["id"]

                page.wait_for_url("**/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert not any(c["name"] == SESSION_COOKIE for c in context.cookies())
            finally:
                browser.close()

        if local_server:
            with db.new_session() as s:
                acc1 = s.scalar(select(Account).where(Account.login_id == login_id_1))
                acc2 = s.scalar(select(Account).where(Account.login_id == login_id_2))
                assert acc1 is not None and acc2 is not None
                assert acc1.id != acc2.id
                assert acc1.password_hash.startswith("$argon2id$")
                assert password_1 not in acc1.password_hash
                assert s.scalar(select(func.count()).select_from(AuthSession)) == 0
    finally:
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=5)
        if local_server:
            db.get_engine().dispose()
