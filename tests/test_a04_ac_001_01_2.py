import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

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


def _ensure_frontend_dist() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    frontend_dir = root_dir / "frontend"
    dist_dir = frontend_dir / "dist"
    if not (dist_dir / "index.html").is_file():
        if not (frontend_dir / "node_modules").exists():
            subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return dist_dir


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_server(base_url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.05)
    raise RuntimeError(f"서버가 시작되지 않았습니다: {base_url}")


def test_AC_001_01_signup_redirects_to_login_screen(tmp_path, monkeypatch):
    dist_dir = _ensure_frontend_dist()
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    app = create_app(static_dir=str(dist_dir))
    server = _BackgroundServer(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        _wait_for_server(base_url)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                context = browser.new_context()
                page = context.new_page()

                page.goto(f"{base_url}/signup")
                expect(page.get_by_role("heading", name="회원가입")).to_be_visible()

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입").click()

                page.wait_for_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert all(c["name"] != SESSION_COOKIE for c in context.cookies())

                page.get_by_role("link", name="회원가입으로 이동").click()
                page.wait_for_url(f"{base_url}/signup")
                page.get_by_label("아이디").fill("bob0001")
                page.get_by_label("비밀번호").fill("password2")
                page.get_by_role("button", name="가입").click()

                page.wait_for_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert all(c["name"] != SESSION_COOKIE for c in context.cookies())

                page.goto(f"{base_url}/")
                page.wait_for_url(f"{base_url}/login")
                expect(page.get_by_text("로그인해 주세요.")).to_be_visible()
            finally:
                browser.close()

        with db.new_session() as session:
            alice = session.scalar(select(Account).where(Account.login_id == "alice01"))
            bob = session.scalar(select(Account).where(Account.login_id == "bob0001"))
            session_count = session.scalar(select(func.count()).select_from(AuthSession))

            assert alice is not None
            assert bob is not None
            assert alice.id != bob.id
            assert alice.password_hash.startswith("$argon2id$")
            assert "password1" not in alice.password_hash
            assert session_count == 0
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
