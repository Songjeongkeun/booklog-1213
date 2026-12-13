import re
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.main import create_app


def _ensure_frontend_built(root_dir: Path) -> Path:
    dist_dir = root_dir / "frontend" / "dist"
    if not (dist_dir / "index.html").is_file():
        subprocess.run(["npm", "run", "build"], cwd=root_dir / "frontend", check=True)
    return dist_dir


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_server(base_url: str, thread: threading.Thread, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not thread.is_alive():
            raise RuntimeError("테스트 서버가 예기치 않게 종료되었습니다.")
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.1)
    raise TimeoutError("테스트 서버 시작 대기 시간이 초과되었습니다.")


def test_AC_005_02_empty_list_and_detail_fields_display(tmp_path, monkeypatch):
    root_dir = Path(__file__).resolve().parent.parent
    dist_dir = _ensure_frontend_built(root_dir)

    monkeypatch.setenv("DB_PATH", str(tmp_path / "test_ui.db"))
    db.configure()
    db.init_db()

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    fastapi_app = create_app(static_dir=str(dist_dir))
    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        _wait_for_server(base_url, thread)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(f"{base_url}/signup")
                page.fill("#signup-id", "reader01")
                page.fill("#signup-pw", "password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.fill("#login-id", "reader01")
                page.fill("#login-pw", "password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")

                expect(page.get_by_text("등록된 도서가 없습니다.")).to_be_visible()
                expect(page.locator("ul.book-list")).to_have_count(0)

                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.fill("#book-title", "테스트 주도 개발")
                page.fill("#book-author", "켄트 벡")
                page.fill("#book-total", "280")
                page.get_by_role("button", name="저장").click()

                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

                dts = page.locator("dl.detail dt")
                dds = page.locator("dl.detail dd")
                expect(dts).to_have_text(["제목", "저자", "전체 페이지 수", "읽은 페이지 수", "독서 상태"])
                expect(dds).to_have_text(["테스트 주도 개발", "켄트 벡", "280", "0", "읽을 예정"])

                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_text("등록된 도서가 없습니다.")).to_have_count(0)

                page.locator("ul.book-list a", has_text="테스트 주도 개발").click()
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

                page.fill("#pages-read", "120")
                page.get_by_role("button", name="진행 상태 저장").click()
                expect(dds).to_have_text(["테스트 주도 개발", "켄트 벡", "280", "120", "읽는 중"])
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        db.get_engine().dispose()
