import re
import socket
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.config import SESSION_COOKIE
from app.main import create_app


class _BackgroundServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_AC_003_02_terminated_session_redirects_protected_screen(tmp_path, monkeypatch):
    root_dir = Path(__file__).resolve().parent.parent
    frontend_dir = root_dir / "frontend"
    dist_dir = frontend_dir / "dist"
    if not (dist_dir / "index.html").is_file():
        subprocess.run(["npm", "run", "build"], cwd=str(frontend_dir), check=True)

    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    fastapi_app = create_app(static_dir=str(dist_dir))
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = _BackgroundServer(
        uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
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
            raise RuntimeError("테스트 서버가 시작되지 않았습니다.")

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
                expect(page.get_by_test_id("login-id")).to_have_text("alice01")

                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.get_by_label("제목").fill("테스트 도서")
                page.get_by_label("저자").fill("테스트 저자")
                page.get_by_label("전체 페이지 수").fill("200")
                page.get_by_role("button", name="저장").click()
                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()

                book_path = urlsplit(page.url).path
                saved_cookies = [
                    c for c in context.cookies() if c["name"] == SESSION_COOKIE
                ]
                assert len(saved_cookies) == 1
                terminated_token = saved_cookies[0]["value"]

                page.get_by_role("button", name="로그아웃").click()
                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()

                protected_paths = ["/", "/books/new", book_path, f"{book_path}/edit"]

                for path in protected_paths:
                    page.goto(f"{base_url}{path}")
                    expect(page).to_have_url(f"{base_url}/login")
                    expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                    expect(page.get_by_text("로그인해 주세요.")).to_be_visible()
                    expect(page.get_by_role("heading", name="내 도서 목록")).to_have_count(0)
                    expect(page.get_by_role("heading", name="도서 상세")).to_have_count(0)

                context.add_cookies(
                    [
                        {
                            "name": SESSION_COOKIE,
                            "value": terminated_token,
                            "url": base_url,
                            "httpOnly": True,
                            "sameSite": "Lax",
                        }
                    ]
                )

                for path in protected_paths:
                    page.goto(f"{base_url}{path}")
                    expect(page).to_have_url(f"{base_url}/login")
                    expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                    expect(page.get_by_text("로그인해 주세요.")).to_be_visible()
                    expect(page.get_by_text("테스트 도서")).to_have_count(0)
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
