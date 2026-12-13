import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.main import create_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _ensure_frontend_dist(root_dir: Path) -> Path:
    dist_dir = root_dir / "frontend" / "dist"
    if not (dist_dir / "index.html").is_file():
        subprocess.run(["npm", "run", "build"], cwd=str(root_dir / "frontend"), check=True)
    return dist_dir


def test_AC_005_02_detail_displays_book_fields_and_empty_list_notice(tmp_path, monkeypatch):
    root_dir = Path(__file__).resolve().parent.parent
    dist_dir = _ensure_frontend_dist(root_dir)

    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()
    fastapi_app = create_app(static_dir=str(dist_dir))

    port = _find_free_port()
    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + 10.0
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            raise RuntimeError("테스트 서버 시작에 실패했습니다.")
        time.sleep(0.05)

    base_url = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            page.goto(f"{base_url}/signup")
            page.locator("#signup-id").fill("reader01")
            page.locator("#signup-pw").fill("password123")
            page.get_by_role("button", name="가입").click()

            expect(page).to_have_url(re.compile(r"/login$"))
            page.locator("#login-id").fill("reader01")
            page.locator("#login-pw").fill("password123")
            page.get_by_role("button", name="로그인").click()

            expect(page).to_have_url(f"{base_url}/")
            expect(page.locator("h1")).to_have_text("내 도서 목록")
            empty_notice = page.locator("p.empty")
            expect(empty_notice).to_be_visible()
            expect(empty_notice).to_have_text("등록된 도서가 없습니다.")

            page.get_by_role("button", name="도서 등록").click()
            expect(page).to_have_url(f"{base_url}/books/new")
            page.locator("#book-title").fill("클린 아키텍처")
            page.locator("#book-author").fill("로버트 마틴")
            page.locator("#book-total").fill("350")
            page.get_by_role("button", name="저장").click()

            expect(page).to_have_url(re.compile(r"/books/\d+$"))
            expect(page.locator("h1")).to_have_text("도서 상세")

            def detail_value(label: str):
                return page.locator(
                    f"xpath=//dl[contains(@class,'detail')]/dt[normalize-space()='{label}']/following-sibling::dd[1]"
                )

            expect(detail_value("제목")).to_have_text("클린 아키텍처")
            expect(detail_value("저자")).to_have_text("로버트 마틴")
            expect(detail_value("전체 페이지 수")).to_have_text("350")
            expect(detail_value("읽은 페이지 수")).to_have_text("0")
            expect(detail_value("독서 상태")).to_have_text("읽을 예정")

            page.locator("#pages-read").fill("120")
            page.get_by_role("button", name="진행 상태 저장").click()

            expect(detail_value("읽은 페이지 수")).to_have_text("120")
            expect(detail_value("독서 상태")).to_have_text("읽는 중")

            page.get_by_role("button", name="목록").click()
            expect(page).to_have_url(f"{base_url}/")
            expect(page.locator("p.empty")).to_have_count(0)
            page.locator(".book-item a").filter(has_text="클린 아키텍처").click()

            expect(page).to_have_url(re.compile(r"/books/\d+$"))
            expect(detail_value("제목")).to_have_text("클린 아키텍처")
            expect(detail_value("저자")).to_have_text("로버트 마틴")
            expect(detail_value("전체 페이지 수")).to_have_text("350")
            expect(detail_value("읽은 페이지 수")).to_have_text("120")
            expect(detail_value("독서 상태")).to_have_text("읽는 중")

            context.close()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
