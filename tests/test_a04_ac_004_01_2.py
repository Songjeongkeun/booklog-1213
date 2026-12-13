import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import select

from app import db
from app.config import ROOT_DIR, load_settings
from app.db import Account, Book
from app.main import create_app


def _ensure_frontend_build() -> Path:
    static_dir = Path(load_settings().static_dir)
    if (static_dir / "index.html").is_file():
        return static_dir
    frontend_dir = ROOT_DIR / "frontend"
    if not (frontend_dir / "node_modules").exists():
        subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
    subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    assert (static_dir / "index.html").is_file()
    return static_dir


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def live_server(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    static_dir = _ensure_frontend_build()
    db.configure()
    db.init_db()
    app = create_app(static_dir=str(static_dir))

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                break
        except httpx.HTTPError:
            pass
        if not thread.is_alive():
            raise RuntimeError("테스트 서버가 시작되지 않았습니다.")
        time.sleep(0.1)
    else:
        server.should_exit = True
        thread.join(timeout=5)
        raise RuntimeError("테스트 서버 응답 대기 시간이 초과되었습니다.")

    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()


def test_AC_004_01_create_book_redirects_to_detail_screen(live_server):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            context = browser.new_context()
            page = context.new_page()

            page.goto(f"{live_server}/signup")
            page.get_by_label("아이디").fill("alice01")
            page.get_by_label("비밀번호").fill("password1")
            page.get_by_role("button", name="가입").click()
            expect(page).to_have_url(re.compile(r"/login$"))

            page.get_by_label("아이디").fill("alice01")
            page.get_by_label("비밀번호").fill("password1")
            page.get_by_role("button", name="로그인").click()
            expect(page).to_have_url(re.compile(r"/$"))
            expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()

            page.get_by_role("button", name="도서 등록").click()
            expect(page).to_have_url(re.compile(r"/books/new$"))
            expect(page.get_by_role("heading", name="도서 등록")).to_be_visible()

            page.get_by_label("제목").fill("클린 코드")
            page.get_by_label("저자").fill("로버트 마틴")
            page.get_by_label("전체 페이지 수").fill("464")

            with page.expect_response(
                lambda res: res.url.endswith("/api/books")
                and res.request.method == "POST"
            ) as res_info1:
                page.get_by_role("button", name="저장").click()

            resp1 = res_info1.value
            assert resp1.status == 201
            created1 = resp1.json()
            book_id1 = created1["id"]
            assert isinstance(book_id1, int) and book_id1 > 0

            expect(page).to_have_url(re.compile(rf"/books/{book_id1}$"))
            expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

            detail_values1 = page.locator("dl.detail dd")
            expect(detail_values1.nth(0)).to_have_text("클린 코드")
            expect(detail_values1.nth(1)).to_have_text("로버트 마틴")
            expect(detail_values1.nth(2)).to_have_text("464")
            expect(detail_values1.nth(3)).to_have_text("0")
            expect(detail_values1.nth(4)).to_have_text("읽을 예정")

            page.get_by_role("button", name="목록").click()
            expect(page).to_have_url(re.compile(r"/$"))
            page.get_by_role("button", name="도서 등록").click()
            expect(page).to_have_url(re.compile(r"/books/new$"))

            page.get_by_label("제목").fill("리팩터링")
            page.get_by_label("저자").fill("마틴 파울러")
            page.get_by_label("전체 페이지 수").fill("550")

            with page.expect_response(
                lambda res: res.url.endswith("/api/books")
                and res.request.method == "POST"
            ) as res_info2:
                page.get_by_role("button", name="저장").click()

            resp2 = res_info2.value
            assert resp2.status == 201
            created2 = resp2.json()
            book_id2 = created2["id"]
            assert isinstance(book_id2, int) and book_id2 > 0
            assert book_id2 != book_id1

            expect(page).to_have_url(re.compile(rf"/books/{book_id2}$"))
            expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

            detail_values2 = page.locator("dl.detail dd")
            expect(detail_values2.nth(0)).to_have_text("리팩터링")
            expect(detail_values2.nth(1)).to_have_text("마틴 파울러")
            expect(detail_values2.nth(2)).to_have_text("550")
            expect(detail_values2.nth(3)).to_have_text("0")
            expect(detail_values2.nth(4)).to_have_text("읽을 예정")

            with db.new_session() as s:
                account = s.scalar(select(Account).where(Account.login_id == "alice01"))
                assert account is not None

                book1 = s.scalar(select(Book).where(Book.id == book_id1))
                book2 = s.scalar(select(Book).where(Book.id == book_id2))
                assert book1 is not None and book2 is not None
                assert book1.id != book2.id
                assert book1.owner_account_id == account.id
                assert book2.owner_account_id == account.id
                assert created1["owner_account_id"] == account.id
                assert created2["owner_account_id"] == account.id
                assert book1.title == "클린 코드"
                assert book1.author == "로버트 마틴"
                assert book1.total_pages == 464
                assert book1.pages_read == 0
                assert book2.title == "리팩터링"
                assert book2.author == "마틴 파울러"
                assert book2.total_pages == 550
                assert book2.pages_read == 0
        finally:
            browser.close()
