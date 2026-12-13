import os
import re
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
from app.db import Account, Book
from app.main import create_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _ensure_frontend_dist() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    static_dir = Path(os.environ.get("STATIC_DIR", root_dir / "frontend" / "dist"))
    if not (static_dir / "index.html").is_file():
        frontend_dir = root_dir / "frontend"
        if not (frontend_dir / "node_modules").exists():
            subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return static_dir


def _detail_value(page, label: str):
    return page.locator(
        f"xpath=//dl[contains(@class,'detail')]/dt[normalize-space()='{label}']/following-sibling::dd[1]"
    )


def test_AC_006_01_update_book_reflects_changes_on_detail_screen(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_frontend_dist()
    app = create_app(static_dir=str(static_dir))
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                res = httpx.get(f"{base_url}/health", timeout=0.5)
                if res.status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            raise RuntimeError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/signup")
                page.fill("#signup-id", "alice01")
                page.fill("#signup-pw", "password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.fill("#login-id", "alice01")
                page.fill("#login-pw", "password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")

                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.fill("#book-title", "기존 도서 제목")
                page.fill("#book-author", "기존 저자")
                page.fill("#book-total", "120")
                page.get_by_role("button", name="저장").click()

                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                book_id = int(page.url.rstrip("/").split("/")[-1])

                with db.new_session() as s:
                    account = s.scalar(select(Account).where(Account.login_id == "alice01"))
                    assert account is not None
                    before_book = s.scalar(select(Book).where(Book.id == book_id))
                    assert before_book is not None
                    assert before_book.owner_account_id == account.id
                    original_id = before_book.id
                    original_owner_id = before_book.owner_account_id
                    original_updated_at = before_book.updated_at

                page.get_by_role("button", name="수정").click()
                expect(page).to_have_url(f"{base_url}/books/{original_id}/edit")
                expect(page.get_by_role("heading", name="도서 수정")).to_be_visible()
                expect(page.locator("#book-title")).to_have_value("기존 도서 제목")
                expect(page.locator("#book-author")).to_have_value("기존 저자")
                expect(page.locator("#book-total")).to_have_value("120")

                page.fill("#book-title", "  수정된 도서 제목  ")
                page.fill("#book-author", " 수정된 저자 ")
                page.fill("#book-total", "250")
                page.get_by_role("button", name="저장").click()

                expect(page).to_have_url(f"{base_url}/books/{original_id}")
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                expect(_detail_value(page, "제목")).to_have_text("수정된 도서 제목")
                expect(_detail_value(page, "저자")).to_have_text("수정된 저자")
                expect(_detail_value(page, "전체 페이지 수")).to_have_text("250")
                expect(_detail_value(page, "읽은 페이지 수")).to_have_text("0")
                expect(_detail_value(page, "독서 상태")).to_have_text("읽을 예정")

                page.reload()
                expect(page).to_have_url(f"{base_url}/books/{original_id}")
                expect(_detail_value(page, "제목")).to_have_text("수정된 도서 제목")
                expect(_detail_value(page, "저자")).to_have_text("수정된 저자")
                expect(_detail_value(page, "전체 페이지 수")).to_have_text("250")
                expect(_detail_value(page, "읽은 페이지 수")).to_have_text("0")
                expect(_detail_value(page, "독서 상태")).to_have_text("읽을 예정")

                with db.new_session() as s:
                    books = s.scalars(select(Book)).all()
                    assert len(books) == 1
                    updated_book = books[0]
                    assert updated_book.id == original_id
                    assert updated_book.owner_account_id == original_owner_id
                    assert updated_book.title == "수정된 도서 제목"
                    assert updated_book.author == "수정된 저자"
                    assert updated_book.total_pages == 250
                    assert updated_book.pages_read == 0
                    assert updated_book.updated_at >= original_updated_at
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
