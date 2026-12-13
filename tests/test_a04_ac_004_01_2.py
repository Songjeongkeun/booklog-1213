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


class _QuietServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        return


def _ensure_frontend_dist() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    dist_dir = root_dir / "frontend" / "dist"
    if not (dist_dir / "index.html").is_file():
        subprocess.run(
            ["npm", "run", "build"],
            cwd=str(root_dir / "frontend"),
            check=True,
        )
    return dist_dir


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_AC_004_01_create_book_redirects_to_detail_page(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_frontend_dist()
    app = create_app(static_dir=str(static_dir))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = _QuietServer(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                res = httpx.get(f"{base_url}/health", timeout=1.0)
                if res.status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.05)
        else:
            raise RuntimeError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            try:
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")

                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.get_by_label("제목").fill("클린 코드")
                page.get_by_label("저자").fill("로버트 마틴")
                page.get_by_label("전체 페이지 수").fill("464")

                with page.expect_response(
                    lambda r: r.url.endswith("/api/books") and r.request.method == "POST"
                ) as first_resp_info:
                    page.get_by_role("button", name="저장").click()

                first_resp = first_resp_info.value
                assert first_resp.status == 201
                first_body = first_resp.json()
                first_id = first_body["id"]
                assert isinstance(first_id, int) and first_id > 0

                expect(page).to_have_url(f"{base_url}/books/{first_id}")
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                detail = page.locator("dl.detail")
                expect(detail).to_contain_text("클린 코드")
                expect(detail).to_contain_text("로버트 마틴")
                expect(detail).to_contain_text("464")
                expect(detail).to_contain_text("0")
                expect(detail).to_contain_text("읽을 예정")

                with db.new_session() as session:
                    account = session.scalar(
                        select(Account).where(Account.login_id == "alice01")
                    )
                    assert account is not None
                    assert first_body["owner_account_id"] == account.id

                    saved_first = session.scalar(select(Book).where(Book.id == first_id))
                    assert saved_first is not None
                    assert saved_first.id == first_id
                    assert saved_first.owner_account_id == account.id
                    assert saved_first.title == "클린 코드"
                    assert saved_first.author == "로버트 마틴"
                    assert saved_first.total_pages == 464
                    assert saved_first.pages_read == 0

                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.get_by_label("제목").fill("리팩터링")
                page.get_by_label("저자").fill("마틴 파울러")
                page.get_by_label("전체 페이지 수").fill("320")

                with page.expect_response(
                    lambda r: r.url.endswith("/api/books") and r.request.method == "POST"
                ) as second_resp_info:
                    page.get_by_role("button", name="저장").click()

                second_resp = second_resp_info.value
                assert second_resp.status == 201
                second_body = second_resp.json()
                second_id = second_body["id"]
                assert isinstance(second_id, int) and second_id != first_id

                expect(page).to_have_url(f"{base_url}/books/{second_id}")
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                expect(page.locator("dl.detail")).to_contain_text("리팩터링")

                with db.new_session() as session:
                    account = session.scalar(
                        select(Account).where(Account.login_id == "alice01")
                    )
                    assert account is not None
                    saved_second = session.scalar(select(Book).where(Book.id == second_id))
                    assert saved_second is not None
                    assert saved_second.owner_account_id == account.id
                    assert second_body["owner_account_id"] == account.id
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
