import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import func, select

from app import db
from app.db import Account, Book
from app.main import create_app


class _QuietServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _ensure_frontend_dist() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    frontend_dir = root_dir / "frontend"
    dist_dir = frontend_dir / "dist"
    if not (dist_dir / "index.html").is_file():
        if not (frontend_dir / "node_modules").exists():
            subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return dist_dir


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_AC_006_01_update_book_reflects_on_detail(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    dist_dir = _ensure_frontend_dist()
    app = create_app(static_dir=str(dist_dir))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = _QuietServer(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{base_url}/health", timeout=0.5).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.05)
        else:
            raise RuntimeError("테스트 서버가 시간 내에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            try:
                # 1. 회원가입 및 로그인
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입").click()
                page.wait_for_url(f"{base_url}/login")

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인").click()
                page.wait_for_url(f"{base_url}/")

                # 2. 도서 등록 후 상세 화면 진입
                page.get_by_role("button", name="도서 등록").click()
                page.wait_for_url(f"{base_url}/books/new")
                page.get_by_label("제목").fill("기존 도서 제목")
                page.get_by_label("저자").fill("기존 저자")
                page.get_by_label("전체 페이지 수").fill("100")
                page.get_by_role("button", name="저장").click()
                page.wait_for_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))

                book_id = int(page.url.rsplit("/", 1)[-1])
                with db.new_session() as s:
                    account = s.scalar(select(Account).where(Account.login_id == "alice01"))
                    assert account is not None
                    book_before = s.scalar(select(Book).where(Book.id == book_id))
                    assert book_before is not None
                    assert book_before.owner_account_id == account.id
                    original_owner_id = book_before.owner_account_id

                # 3. 수정 화면으로 이동하여 기존 입력값 확인 후 유효한 입력으로 수정
                page.get_by_role("button", name="수정").click()
                page.wait_for_url(f"{base_url}/books/{book_id}/edit")
                expect(page.get_by_role("heading", name="도서 수정")).to_be_visible()
                expect(page.get_by_label("제목")).to_have_value("기존 도서 제목")
                expect(page.get_by_label("저자")).to_have_value("기존 저자")
                expect(page.get_by_label("전체 페이지 수")).to_have_value("100")

                page.get_by_label("제목").fill("  수정된 도서 제목  ")
                page.get_by_label("저자").fill("  수정된 저자  ")
                page.get_by_label("전체 페이지 수").fill("250")

                with page.expect_response(
                    lambda res: res.url.endswith(f"/api/books/{book_id}")
                    and res.request.method == "PUT"
                ) as put_info:
                    page.get_by_role("button", name="저장").click()

                put_res = put_info.value
                assert put_res.status == 200
                put_body = put_res.json()
                assert put_body["id"] == book_id
                assert put_body["owner_account_id"] == original_owner_id
                assert put_body["title"] == "수정된 도서 제목"
                assert put_body["author"] == "수정된 저자"
                assert put_body["total_pages"] == 250

                # 4. 동일 도서 ID의 상세 화면으로 이동하여 변경 내용 반영 확인
                page.wait_for_url(f"{base_url}/books/{book_id}")
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

                def detail_dd(label: str):
                    return page.locator(
                        f"xpath=//dl[contains(@class,'detail')]//dt[normalize-space()='{label}']/following-sibling::dd[1]"
                    )

                expect(detail_dd("제목")).to_have_text("수정된 도서 제목")
                expect(detail_dd("저자")).to_have_text("수정된 저자")
                expect(detail_dd("전체 페이지 수")).to_have_text("250")
                expect(detail_dd("읽은 페이지 수")).to_have_text("0")
                expect(detail_dd("독서 상태")).to_have_text("읽을 예정")

                # 5. 새로고침 후에도 상세 화면과 DB에 동일 ID·소유자로 변경 내용이 유지됨을 검증
                page.reload()
                expect(detail_dd("제목")).to_have_text("수정된 도서 제목")
                expect(detail_dd("저자")).to_have_text("수정된 저자")
                expect(detail_dd("전체 페이지 수")).to_have_text("250")

                with db.new_session() as s:
                    assert s.scalar(select(func.count()).select_from(Book)) == 1
                    book_after = s.scalar(select(Book).where(Book.id == book_id))
                    assert book_after is not None
                    assert book_after.id == book_id
                    assert book_after.owner_account_id == original_owner_id
                    assert book_after.title == "수정된 도서 제목"
                    assert book_after.author == "수정된 저자"
                    assert book_after.total_pages == 250
                    assert book_after.pages_read == 0
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
