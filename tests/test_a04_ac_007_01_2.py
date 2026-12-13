import os
import re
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
from app.db import Book
from app.main import create_app

ROOT_DIR = Path(__file__).resolve().parent.parent


class _TestServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ensure_frontend_dist() -> Path:
    env_dir = os.environ.get("STATIC_DIR")
    if env_dir:
        p = Path(env_dir)
        if (p / "index.html").is_file():
            return p
    dist = ROOT_DIR / "frontend" / "dist"
    if (dist / "index.html").is_file():
        return dist
    frontend_dir = ROOT_DIR / "frontend"
    if not (frontend_dir / "node_modules").exists():
        subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
    subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return dist


def test_AC_007_01_confirm_delete_in_detail_redirects_to_list(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_frontend_dist()
    application = create_app(static_dir=str(static_dir))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    server = _TestServer(
        uvicorn.Config(application, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{base_url}/health", timeout=0.5).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.05)
        else:
            raise RuntimeError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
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
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()

                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.get_by_label("제목").fill("삭제 대상 도서")
                page.get_by_label("저자").fill("김작가")
                page.get_by_label("전체 페이지 수").fill("200")
                page.get_by_role("button", name="저장").click()

                expect(page).to_have_url(
                    re.compile(rf"^{re.escape(base_url)}/books/\d+$")
                )
                book_id = int(page.url.rsplit("/", 1)[-1])

                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                page.get_by_label("읽은 페이지 수 입력").fill("80")
                page.get_by_role("button", name="진행 상태 저장").click()
                expect(page.locator("dl.detail")).to_contain_text("80")
                expect(page.locator("dl.detail")).to_contain_text("읽는 중")

                with db.new_session() as s:
                    row = s.scalar(select(Book).where(Book.id == book_id))
                    assert row is not None
                    assert row.pages_read == 80

                page.get_by_role("button", name="삭제", exact=True).click()
                dialog = page.get_by_role("dialog")
                expect(dialog).to_be_visible()
                expect(dialog).to_contain_text(
                    "삭제하면 도서와 독서 진행 정보가 영구 삭제됩니다."
                )

                with page.expect_response(
                    lambda res: res.url == f"{base_url}/api/books/{book_id}"
                    and res.request.method == "DELETE"
                ) as resp_info:
                    dialog.get_by_role("button", name="삭제 확인").click()
                assert resp_info.value.status == 204

                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.locator(".book-list")).to_have_count(0)
                expect(page.get_by_text("등록된 도서가 없습니다.")).to_be_visible()

                page.reload()
                expect(page.get_by_text("등록된 도서가 없습니다.")).to_be_visible()

                with db.new_session() as s:
                    assert s.scalar(select(Book).where(Book.id == book_id)) is None

                page.goto(f"{base_url}/books/{book_id}")
                expect(page.get_by_role("alert")).to_have_text(
                    "해당 도서를 찾을 수 없습니다."
                )
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
