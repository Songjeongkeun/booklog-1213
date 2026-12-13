import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.config import load_settings
from app.main import create_app


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _ensure_frontend_dist() -> Path:
    static_dir = Path(load_settings().static_dir)
    if (static_dir / "index.html").is_file():
        return static_dir
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    if not (frontend_dir / "node_modules").exists():
        subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
    subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    dist_dir = frontend_dir / "dist"
    assert (dist_dir / "index.html").is_file()
    return dist_dir


class _QuietServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _wait_until_ready(base_url: str, thread: threading.Thread) -> None:
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        if not thread.is_alive():
            raise RuntimeError("서버 스레드가 예기치 않게 종료되었습니다.")
        try:
            res = httpx.get(f"{base_url}/health", timeout=0.5)
            if res.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.05)
    raise RuntimeError("테스트 서버 시작 시간 초과")


def test_AC_008_01_update_progress_displays_computed_status(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    static_dir = _ensure_frontend_dist()
    db.configure()
    db.init_db()

    app = create_app(static_dir=str(static_dir))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = _QuietServer(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        _wait_until_ready(base_url, thread)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("reader01")
                page.get_by_label("비밀번호").fill("password123")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.get_by_label("아이디").fill("reader01")
                page.get_by_label("비밀번호").fill("password123")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")

                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.get_by_label("제목").fill("테스트 도서")
                page.get_by_label("저자").fill("홍길동")
                page.get_by_label("전체 페이지 수").fill("200")
                page.get_by_role("button", name="저장").click()
                expect(page).to_have_url(re.compile(r"/books/\d+$"))

                pages_read_dd = page.locator("dl.detail dt:has-text('읽은 페이지 수') + dd")
                status_badge = page.locator("dl.detail dt:has-text('독서 상태') + dd .badge")
                pages_input = page.get_by_label("읽은 페이지 수 입력")
                save_button = page.get_by_role("button", name="진행 상태 저장")

                expect(pages_read_dd).to_have_text("0")
                expect(status_badge).to_have_text("읽을 예정")
                expect(pages_input).to_have_value("0")

                for value, expected_status in (
                    ("50", "읽는 중"),
                    ("200", "완독"),
                    ("0", "읽을 예정"),
                    ("120", "읽는 중"),
                ):
                    pages_input.fill(value)
                    save_button.click()
                    expect(pages_read_dd).to_have_text(value)
                    expect(status_badge).to_have_text(expected_status)
                    expect(pages_input).to_have_value(value)

                page.reload()
                expect(pages_read_dd).to_have_text("120")
                expect(status_badge).to_have_text("읽는 중")
                expect(pages_input).to_have_value("120")

                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                book_item = page.locator(".book-item", has_text="테스트 도서")
                expect(book_item.locator(".badge")).to_have_text("읽는 중")
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
