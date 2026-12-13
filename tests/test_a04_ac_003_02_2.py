import os
import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import select

from app import db
from app.config import SESSION_COOKIE
from app.db import Book
from app.main import create_app


class _TestServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _ensure_frontend_dist() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    static_dir = Path(os.environ.get("STATIC_DIR", str(root_dir / "frontend" / "dist")))
    if not (static_dir / "index.html").is_file():
        frontend_dir = root_dir / "frontend"
        if not (frontend_dir / "node_modules").exists():
            subprocess.run(["npm", "install"], cwd=str(frontend_dir), check=True)
        subprocess.run(["npm", "run", "build"], cwd=str(frontend_dir), check=True)
    return static_dir


def test_AC_003_02_revoked_session_cannot_access_protected_pages(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_frontend_dist()
    app = create_app(static_dir=str(static_dir))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = _TestServer(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while not server.started:
            assert thread.is_alive(), "테스트 서버가 시작되지 못했습니다."
            assert time.monotonic() < deadline, "테스트 서버 시작 시간이 초과되었습니다."
            time.sleep(0.05)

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

                # 보호된 상세·수정 화면 검증을 위해 도서 1건 등록
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.locator("#book-title").fill("테스트 도서")
                page.locator("#book-author").fill("홍길동")
                page.locator("#book-total").fill("200")
                page.get_by_role("button", name="저장").click()
                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                expect(page.get_by_text("테스트 도서")).to_be_visible()

                book_id = page.url.rsplit("/", 1)[-1]

                # 로그아웃 전 활성 세션 쿠키 보관 및 두 번째 탭에서 보호 화면 유지
                cookies_before_logout = context.cookies()
                assert any(
                    c["name"] == SESSION_COOKIE and c["value"]
                    for c in cookies_before_logout
                )

                page2 = context.new_page()
                page2.goto(f"{base_url}/books/{book_id}")
                expect(page2.get_by_role("heading", name="도서 상세")).to_be_visible()
                expect(page2.get_by_text("테스트 도서")).to_be_visible()

                # 첫 번째 탭에서 로그아웃 수행
                page.get_by_role("button", name="로그아웃").click()
                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert not any(
                    c["name"] == SESSION_COOKIE and c["value"]
                    for c in context.cookies()
                )

                protected_paths = (
                    "/",
                    "/books/new",
                    f"/books/{book_id}",
                    f"/books/{book_id}/edit",
                )

                # 로그아웃 후 모든 보호 화면 직접 접근 시 로그인 화면으로 이동하고 안내 문구 표시
                for path in protected_paths:
                    page.goto(f"{base_url}{path}")
                    expect(page).to_have_url(f"{base_url}/login")
                    expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                    expect(page.get_by_text("로그인해 주세요.")).to_be_visible()
                    expect(page.get_by_role("heading", name="내 도서 목록")).to_have_count(0)
                    expect(page.get_by_role("heading", name="도서 등록")).to_have_count(0)
                    expect(page.get_by_role("heading", name="도서 상세")).to_have_count(0)
                    expect(page.get_by_role("heading", name="도서 수정")).to_have_count(0)

                # 종료된 세션 쿠키를 다시 설정해도 보호 화면에 접근 불가
                context.add_cookies(cookies_before_logout)
                for path in protected_paths:
                    page.goto(f"{base_url}{path}")
                    expect(page).to_have_url(f"{base_url}/login")
                    expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                    expect(page.get_by_text("로그인해 주세요.")).to_be_visible()
                    expect(page.get_by_text("테스트 도서")).to_have_count(0)

                # 이미 열려 있던 두 번째 탭에서도 종료된 세션으로 상태 변경 시도 시 로그인 화면으로 전환
                page2.locator("#pages-read").fill("25")
                page2.get_by_role("button", name="진행 상태 저장").click()
                expect(page2).to_have_url(f"{base_url}/login")
                expect(page2.get_by_text("로그인해 주세요.")).to_be_visible()

                with db.new_session() as session:
                    book = session.scalar(select(Book).where(Book.id == int(book_id)))
                    assert book is not None
                    assert book.pages_read == 0
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        db.get_engine().dispose()
