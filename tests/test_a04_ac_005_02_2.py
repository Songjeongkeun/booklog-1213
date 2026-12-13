import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.config import ROOT_DIR, load_settings
from app.main import create_app


class _TestServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _ensure_static_dir() -> Path:
    static_dir = Path(load_settings().static_dir)
    if not (static_dir / "index.html").is_file():
        frontend_dir = ROOT_DIR / "frontend"
        if (frontend_dir / "node_modules").is_dir():
            subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    assert (static_dir / "index.html").is_file(), f"빌드된 화면 파일이 없습니다: {static_dir}"
    return static_dir


def test_AC_005_02_detail_shows_fields_and_list_shows_empty_notice(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test_ui.db"))
    static_dir = _ensure_static_dir()

    db.configure()
    db.init_db()

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    application = create_app(static_dir=str(static_dir))
    server = _TestServer(
        uvicorn.Config(application, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while not server.started:
            assert thread.is_alive(), "테스트 서버 시작에 실패했습니다."
            assert time.monotonic() < deadline, "테스트 서버 시작 시간이 초과되었습니다."
            time.sleep(0.05)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page()

                # 회원가입 후 로그인하여 빈 도서 목록 화면으로 이동한다.
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")

                # 등록된 도서가 없으면 빈 목록 안내를 표시한다.
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.locator(".empty")).to_have_text("등록된 도서가 없습니다.")
                expect(page.locator(".book-item")).to_have_count(0)

                # 도서를 등록해 상세 화면으로 이동하고 5가지 필드를 확인한다.
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.get_by_label("제목").fill("클린 코드")
                page.get_by_label("저자").fill("로버트 마틴")
                page.get_by_label("전체 페이지 수").fill("464")
                page.get_by_role("button", name="저장").click()
                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))

                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                detail_labels = page.locator("dl.detail dt")
                detail_values = page.locator("dl.detail dd")
                expect(detail_labels).to_have_text(
                    ["제목", "저자", "전체 페이지 수", "읽은 페이지 수", "독서 상태"]
                )
                expect(detail_values.nth(0)).to_have_text("클린 코드")
                expect(detail_values.nth(1)).to_have_text("로버트 마틴")
                expect(detail_values.nth(2)).to_have_text("464")
                expect(detail_values.nth(3)).to_have_text("0")
                expect(detail_values.nth(4)).to_have_text("읽을 예정")

                # 읽은 페이지 수를 저장한 뒤 목록에서 재진입해도 상세 화면의 모든 필드가 올바르게 표시된다.
                page.get_by_label("읽은 페이지 수 입력").fill("120")
                page.get_by_role("button", name="진행 상태 저장").click()
                expect(detail_values.nth(3)).to_have_text("120")
                expect(detail_values.nth(4)).to_have_text("읽는 중")

                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.locator(".empty")).to_have_count(0)
                page.locator(".book-item a").first.click()

                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                expect(detail_values.nth(0)).to_have_text("클린 코드")
                expect(detail_values.nth(1)).to_have_text("로버트 마틴")
                expect(detail_values.nth(2)).to_have_text("464")
                expect(detail_values.nth(3)).to_have_text("120")
                expect(detail_values.nth(4)).to_have_text("읽는 중")
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        db.get_engine().dispose()
