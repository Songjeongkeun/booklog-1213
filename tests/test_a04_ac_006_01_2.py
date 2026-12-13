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
        return int(sock.getsockname()[1])


def _resolve_static_dir() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    static_dir = Path(os.environ.get("STATIC_DIR", str(root_dir / "frontend" / "dist")))
    if not (static_dir / "index.html").is_file():
        subprocess.run(["npm", "run", "build"], cwd=str(root_dir / "frontend"), check=True)
    return static_dir


def _wait_for_server(base_url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(f"{base_url}/health", timeout=0.5)
            if resp.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise RuntimeError(f"서버가 {timeout}초 내에 시작되지 않았습니다: {base_url}")


def test_AC_006_01_update_book_reflects_changes_on_detail_page(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _resolve_static_dir()
    fastapi_app = create_app(static_dir=str(static_dir))
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        _wait_for_server(base_url)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                context = browser.new_context()
                page = context.new_page()

                # 회원가입 후 로그인
                page.goto(f"{base_url}/signup")
                page.locator("#signup-id").fill("alice01")
                page.locator("#signup-pw").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.locator("#login-id").fill("alice01")
                page.locator("#login-pw").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")

                # 도서 등록 후 상세 화면 이동
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.locator("#book-title").fill("기존 제목")
                page.locator("#book-author").fill("기존 저자")
                page.locator("#book-total").fill("200")
                page.get_by_role("button", name="저장").click()

                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                book_id = int(page.url.rstrip("/").split("/")[-1])

                with db.new_session() as s:
                    account = s.scalar(select(Account).where(Account.login_id == "alice01"))
                    before_book = s.scalar(select(Book).where(Book.id == book_id))
                assert account is not None
                assert before_book is not None
                original_id = before_book.id
                original_owner_id = before_book.owner_account_id
                assert original_owner_id == account.id

                # 수정 화면으로 이동해 기존 값 확인
                page.get_by_role("button", name="수정").click()
                expect(page).to_have_url(f"{base_url}/books/{book_id}/edit")
                expect(page.get_by_role("heading", name="도서 수정")).to_be_visible()
                expect(page.locator("#book-title")).to_have_value("기존 제목")
                expect(page.locator("#book-author")).to_have_value("기존 저자")
                expect(page.locator("#book-total")).to_have_value("200")

                # 유효한 입력으로 수정 후 저장
                page.locator("#book-title").fill("  수정된 책 제목  ")
                page.locator("#book-author").fill(" 수정된 저자 ")
                page.locator("#book-total").fill("350")

                with page.expect_response(
                    lambda r: r.url.endswith(f"/api/books/{book_id}") and r.request.method == "PUT"
                ) as resp_info:
                    page.get_by_role("button", name="저장").click()

                put_resp = resp_info.value
                assert put_resp.status == 200
                put_data = put_resp.json()
                assert put_data["id"] == original_id
                assert put_data["owner_account_id"] == original_owner_id
                assert put_data["title"] == "수정된 책 제목"
                assert put_data["author"] == "수정된 저자"
                assert put_data["total_pages"] == 350

                # 상세 화면 이동 및 변경 내용 반영 검증
                expect(page).to_have_url(f"{base_url}/books/{book_id}")
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                expect(page.locator("dl.detail dt:text-is('제목') + dd")).to_have_text("수정된 책 제목")
                expect(page.locator("dl.detail dt:text-is('저자') + dd")).to_have_text("수정된 저자")
                expect(page.locator("dl.detail dt:text-is('전체 페이지 수') + dd")).to_have_text("350")
                expect(page.locator("dl.detail dt:text-is('읽은 페이지 수') + dd")).to_have_text("0")
                expect(page.locator("dl.detail dt:text-is('독서 상태') + dd")).to_have_text("읽을 예정")

                # 새로고침 후에도 상세 화면에 변경 내용 유지
                page.reload()
                expect(page).to_have_url(f"{base_url}/books/{book_id}")
                expect(page.locator("dl.detail dt:text-is('제목') + dd")).to_have_text("수정된 책 제목")
                expect(page.locator("dl.detail dt:text-is('저자') + dd")).to_have_text("수정된 저자")
                expect(page.locator("dl.detail dt:text-is('전체 페이지 수') + dd")).to_have_text("350")

                # DB에서 도서 ID와 소유자 계정 ID 유지 및 저장 확인
                with db.new_session() as s:
                    rows = s.scalars(select(Book)).all()
                assert len(rows) == 1
                updated_book = rows[0]
                assert updated_book.id == original_id
                assert updated_book.owner_account_id == original_owner_id
                assert updated_book.title == "수정된 책 제목"
                assert updated_book.author == "수정된 저자"
                assert updated_book.total_pages == 350
                assert updated_book.updated_at >= before_book.updated_at
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
