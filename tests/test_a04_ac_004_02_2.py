import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

from app import db
from app.config import ROOT_DIR, load_settings
from app.main import create_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ensure_frontend_built() -> None:
    index_file = Path(load_settings().static_dir) / "index.html"
    if not index_file.is_file():
        subprocess.run(
            ["npm", "run", "build"],
            cwd=str(ROOT_DIR / "frontend"),
            check=True,
        )


def test_AC_004_02_new_book_displays_zero_pages_and_planned_status(tmp_path, monkeypatch):
    import uvicorn

    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    _ensure_frontend_built()
    db.configure()
    db.init_db()

    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(
        uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning")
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
                time.sleep(0.1)
        else:
            raise RuntimeError("서버가 제시간에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(re.compile(r"/login$"))

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")

                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.get_by_label("제목").fill("클린 코드")
                page.get_by_label("저자").fill("로버트 마틴")
                page.get_by_label("전체 페이지 수").fill("464")
                page.get_by_role("button", name="저장").click()

                expect(page).to_have_url(re.compile(r"/books/\d+$"))
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

                pages_read_value = page.locator("dt:has-text('읽은 페이지 수') + dd")
                expect(pages_read_value).to_have_text("0")
                expect(page.locator("#pages-read")).to_have_value("0")

                status_badge = page.locator("dt:has-text('독서 상태') + dd .badge")
                expect(status_badge).to_have_text("읽을 예정")
                expect(status_badge).to_have_class(re.compile(r"\bplanned\b"))

                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                book_item = page.locator(".book-item", has_text="클린 코드")
                expect(book_item.locator(".badge")).to_have_text("읽을 예정")
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
