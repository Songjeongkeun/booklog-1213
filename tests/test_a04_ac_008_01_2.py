from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
import threading
import time
import uuid

import httpx
from playwright.sync_api import expect, sync_playwright
import uvicorn

from app import db
from app.config import ROOT_DIR, load_settings
from app.main import create_app


def _wait_health(url: str, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{url}/health", timeout=1.0)
            if r.status_code == 200 and r.json().get("status") == "ok":
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    return False


@contextmanager
def _app_base_url(tmp_path, monkeypatch):
    env_url = os.environ.get("BASE_URL")
    if env_url:
        yield env_url.rstrip("/")
        return

    default_url = "http://localhost:8080"
    if _wait_health(default_url, timeout=0.5):
        yield default_url
        return

    static_dir = Path(load_settings().static_dir)
    if not (static_dir / "index.html").is_file():
        frontend_dir = ROOT_DIR / "frontend"
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
        static_dir = frontend_dir / "dist"

    monkeypatch.setenv("DB_PATH", str(tmp_path / "e2e.db"))
    db.configure()
    db.init_db()

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    server = uvicorn.Server(
        uvicorn.Config(
            create_app(static_dir=str(static_dir)),
            host="127.0.0.1",
            port=port,
            log_level="warning",
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    try:
        assert _wait_health(base_url, timeout=10.0), "테스트 서버가 시작되지 않았습니다."
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()


def test_AC_008_01_update_progress_displays_computed_status(tmp_path, monkeypatch):
    login_id = f"user{uuid.uuid4().hex[:10]}"
    password = "password123"
    title = f"독서진행테스트-{uuid.uuid4().hex[:6]}"
    author = "홍길동"

    with _app_base_url(tmp_path, monkeypatch) as base_url:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            try:
                page.goto(f"{base_url}/signup")
                page.fill("#signup-id", login_id)
                page.fill("#signup-pw", password)
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.fill("#login-id", login_id)
                page.fill("#login-pw", password)
                page.get_by_role("button", name="로그인").click()
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()

                page.get_by_role("button", name="도서 등록").click()
                expect(page.get_by_role("heading", name="도서 등록")).to_be_visible()

                page.fill("#book-title", title)
                page.fill("#book-author", author)
                page.fill("#book-total", "200")
                page.get_by_role("button", name="저장").click()
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

                pages_dd = page.locator("dl.detail dt:text-is('읽은 페이지 수') + dd")
                status_badge = page.locator("dl.detail dt:text-is('독서 상태') + dd .badge")
                pages_input = page.locator("#pages-read")
                save_button = page.get_by_role("button", name="진행 상태 저장")

                expect(pages_dd).to_have_text("0")
                expect(status_badge).to_have_text("읽을 예정")

                pages_input.fill("1")
                save_button.click()
                expect(pages_dd).to_have_text("1")
                expect(status_badge).to_have_text("읽는 중")

                pages_input.fill("200")
                save_button.click()
                expect(pages_dd).to_have_text("200")
                expect(status_badge).to_have_text("완독")

                pages_input.fill("100")
                save_button.click()
                expect(pages_dd).to_have_text("100")
                expect(status_badge).to_have_text("읽는 중")

                page.reload()
                expect(pages_dd).to_have_text("100")
                expect(status_badge).to_have_text("읽는 중")
                expect(pages_input).to_have_value("100")

                page.get_by_role("button", name="목록").click()
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                book_item = page.locator(".book-item", has_text=title)
                expect(book_item.locator(".badge")).to_have_text("읽는 중")

                book_item.locator("a").click()
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                pages_input.fill("0")
                save_button.click()
                expect(pages_dd).to_have_text("0")
                expect(status_badge).to_have_text("읽을 예정")
            finally:
                browser.close()
