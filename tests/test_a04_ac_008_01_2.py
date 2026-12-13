import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.config import load_settings
from app.main import create_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _ensure_frontend_dist() -> Path:
    static_dir = Path(load_settings().static_dir)
    if (static_dir / "index.html").is_file():
        return static_dir
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return static_dir


def _wait_for_server(base_url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=1.0) as res:
                if res.status == 200:
                    return
        except Exception:
            time.sleep(0.05)
    raise RuntimeError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")


def test_AC_008_01_update_progress_displays_computed_reading_status(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_frontend_dist()
    app = create_app(static_dir=str(static_dir))
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        _wait_for_server(base_url)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()

            page.goto(f"{base_url}/signup")
            page.get_by_label("아이디").fill("reader01")
            page.get_by_label("비밀번호").fill("password1")
            page.get_by_role("button", name="가입").click()
            expect(page.get_by_role("heading", name="로그인")).to_be_visible()

            page.get_by_label("아이디").fill("reader01")
            page.get_by_label("비밀번호").fill("password1")
            page.get_by_role("button", name="로그인").click()
            expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()

            page.get_by_role("button", name="도서 등록").click()
            expect(page.get_by_role("heading", name="도서 등록")).to_be_visible()
            page.get_by_label("제목").fill("독서 진행 테스트")
            page.get_by_label("저자").fill("홍길동")
            page.get_by_label("전체 페이지 수").fill("100")
            page.get_by_role("button", name="저장").click()
            expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

            pages_read_dd = page.locator("dl.detail dt:has-text('읽은 페이지 수') + dd")
            status_badge = page.locator("dl.detail dt:has-text('독서 상태') + dd .badge")
            pages_input = page.get_by_label("읽은 페이지 수 입력")
            save_button = page.get_by_role("button", name="진행 상태 저장")

            expect(pages_read_dd).to_have_text("0")
            expect(status_badge).to_have_text("읽을 예정")

            # 0 < 읽은 페이지 수 < 전체 페이지 수 -> 읽는 중
            pages_input.fill("45")
            save_button.click()
            expect(pages_read_dd).to_have_text("45")
            expect(status_badge).to_have_text("읽는 중")

            page.reload()
            expect(pages_read_dd).to_have_text("45")
            expect(status_badge).to_have_text("읽는 중")

            # 읽은 페이지 수 == 전체 페이지 수 -> 완독
            pages_input.fill("100")
            save_button.click()
            expect(pages_read_dd).to_have_text("100")
            expect(status_badge).to_have_text("완독")

            page.get_by_role("button", name="목록").click()
            expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
            expect(page.locator(".book-item .badge")).to_have_text("완독")

            page.locator(".book-item a").first.click()
            expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
            expect(pages_read_dd).to_have_text("100")
            expect(status_badge).to_have_text("완독")

            # 읽은 페이지 수 == 0 -> 읽을 예정
            pages_input.fill("0")
            save_button.click()
            expect(pages_read_dd).to_have_text("0")
            expect(status_badge).to_have_text("읽을 예정")

            context.close()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
