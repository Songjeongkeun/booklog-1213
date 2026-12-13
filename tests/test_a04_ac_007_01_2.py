import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import select

from app import db
from app.db import Book
from app.main import create_app

ROOT_DIR = Path(__file__).resolve().parent.parent


class _BackgroundServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ensure_frontend_dist() -> Path:
    dist_dir = ROOT_DIR / "frontend" / "dist"
    if not (dist_dir / "index.html").is_file():
        subprocess.run(
            ["npm", "run", "build"],
            cwd=ROOT_DIR / "frontend",
            check=True,
        )
    return dist_dir


@pytest.fixture
def live_server(tmp_path, monkeypatch):
    dist_dir = _ensure_frontend_dist()
    monkeypatch.setenv("DB_PATH", str(tmp_path / "e2e.db"))
    db.configure()
    db.init_db()

    app = create_app(static_dir=str(dist_dir))
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = _BackgroundServer(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + 10.0
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("테스트 서버가 시작되지 않았습니다.")
        if time.monotonic() > deadline:
            raise TimeoutError("테스트 서버 시작 대기 시간이 초과되었습니다.")
        time.sleep(0.05)

    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        db.get_engine().dispose()


def test_AC_007_01_delete_confirm_redirects_to_list(live_server):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        try:
            page.goto(f"{live_server}/signup")
            page.locator("#signup-id").fill("alice01")
            page.locator("#signup-pw").fill("password1")
            page.get_by_role("button", name="가입", exact=True).click()
            expect(page).to_have_url(f"{live_server}/login")

            page.locator("#login-id").fill("alice01")
            page.locator("#login-pw").fill("password1")
            page.get_by_role("button", name="로그인", exact=True).click()
            expect(page).to_have_url(f"{live_server}/")
            expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()

            page.get_by_role("button", name="도서 등록", exact=True).click()
            expect(page).to_have_url(f"{live_server}/books/new")
            page.locator("#book-title").fill("삭제할 도서")
            page.locator("#book-author").fill("테스트 저자")
            page.locator("#book-total").fill("200")
            page.get_by_role("button", name="저장", exact=True).click()

            expect(page).to_have_url(re.compile(rf"^{re.escape(live_server)}/books/\d+$"))
            expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
            book_id = int(page.url.rsplit("/", 1)[-1])

            page.locator("#pages-read").fill("85")
            page.get_by_role("button", name="진행 상태 저장", exact=True).click()
            expect(page.locator("dd", has_text="85")).to_be_visible()
            expect(page.locator(".badge", has_text="읽는 중")).to_be_visible()

            page.get_by_role("button", name="삭제", exact=True).click()
            dialog = page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            expect(dialog).to_contain_text(
                "이 도서를 삭제하시겠습니까? 삭제하면 도서와 독서 진행 정보가 영구 삭제됩니다."
            )
            dialog.get_by_role("button", name="삭제 확인", exact=True).click()

            expect(page).to_have_url(f"{live_server}/")
            expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
            expect(page.get_by_text("삭제할 도서")).to_have_count(0)
            expect(page.get_by_text("등록된 도서가 없습니다.")).to_be_visible()

            with db.new_session() as s:
                assert s.scalar(select(Book).where(Book.id == book_id)) is None

            page.goto(f"{live_server}/books/{book_id}")
            expect(page.get_by_role("alert")).to_have_text("해당 도서를 찾을 수 없습니다.")
            assert page.request.get(f"{live_server}/api/books/{book_id}").status == 404
        finally:
            context.close()
            browser.close()
