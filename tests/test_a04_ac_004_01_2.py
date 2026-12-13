import re
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import select

from app import db
from app.db import Account, Book
from app.main import create_app


class _QuietServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ensure_frontend_dist() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    frontend_dir = root_dir / "frontend"
    dist_dir = frontend_dir / "dist"
    if not (dist_dir / "index.html").is_file():
        subprocess.run(["npm", "run", "build"], cwd=str(frontend_dir), check=True)
    return dist_dir


def test_AC_004_01_create_book_redirects_to_detail(tmp_path, monkeypatch):
    dist_dir = _ensure_frontend_dist()
    monkeypatch.setenv("DB_PATH", str(tmp_path / "e2e.db"))
    db.configure()
    db.init_db()

    app = create_app(static_dir=str(dist_dir))
    port = _free_port()
    server = _QuietServer(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{base_url}/health", timeout=1) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.05)
        else:
            raise RuntimeError("서버가 제한 시간 내에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page()

                # 회원가입 후 로그인
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")

                # 도서 등록 화면으로 이동해 유효한 필수값 입력 후 저장
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")
                expect(page.get_by_role("heading", name="도서 등록")).to_be_visible()

                page.get_by_label("제목").fill("클린 코드")
                page.get_by_label("저자").fill("로버트 마틴")
                page.get_by_label("전체 페이지 수").fill("464")
                page.get_by_role("button", name="저장").click()

                # 도서 상세 화면(/books/{id})으로 이동 확인
                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                book_id_1 = int(page.url.rstrip("/").split("/")[-1])

                detail = page.locator("dl.detail")
                expect(detail).to_contain_text("클린 코드")
                expect(detail).to_contain_text("로버트 마틴")
                expect(detail).to_contain_text("464")
                expect(detail).to_contain_text("읽을 예정")

                # 두 번째 도서를 등록해 고유 도서 ID 부여 및 상세 화면 이동 확인
                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.get_by_label("제목").fill("클린 코드")
                page.get_by_label("저자").fill("로버트 마틴")
                page.get_by_label("전체 페이지 수").fill("464")
                page.get_by_role("button", name="저장").click()

                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                book_id_2 = int(page.url.rstrip("/").split("/")[-1])
                assert book_id_2 != book_id_1
            finally:
                browser.close()

        # DB에 고유 도서 ID와 소유자 계정 ID가 저장되었는지 검증
        with db.new_session() as s:
            account = s.scalar(select(Account).where(Account.login_id == "alice01"))
            assert account is not None
            book1 = s.scalar(select(Book).where(Book.id == book_id_1))
            book2 = s.scalar(select(Book).where(Book.id == book_id_2))
            assert book1 is not None and book2 is not None
            assert book1.id != book2.id
            assert book1.owner_account_id == account.id
            assert book2.owner_account_id == account.id
            assert book1.title == "클린 코드"
            assert book1.author == "로버트 마틴"
            assert book1.total_pages == 464
            assert book1.pages_read == 0
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
