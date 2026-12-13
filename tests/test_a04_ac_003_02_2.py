import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.config import MSG_LOGIN_REQUIRED, SESSION_COOKIE, load_settings
from app.main import create_app


def _ensure_frontend_dist() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    configured = Path(load_settings().static_dir)
    if (configured / "index.html").is_file():
        return configured
    dist_dir = root_dir / "frontend" / "dist"
    if not (dist_dir / "index.html").is_file():
        frontend_dir = root_dir / "frontend"
        if not (frontend_dir / "node_modules").is_dir():
            subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return dist_dir


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_AC_003_02_revoked_session_cannot_access_protected_screen(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    dist_dir = _ensure_frontend_dist()
    app = create_app(static_dir=str(dist_dir))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{base_url}/health", timeout=1.0) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.05)
        else:
            raise RuntimeError("테스트 서버가 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()

            try:
                # 회원가입 후 로그인하여 보호된 화면 접근 확인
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

                # 도서 등록으로 상세·수정 보호 화면 경로 확보
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.get_by_label("제목").fill("테스트 도서")
                page.get_by_label("저자").fill("홍길동")
                page.get_by_label("전체 페이지 수").fill("120")
                page.get_by_role("button", name="저장").click()
                expect(page.get_by_role("heading", name="도서 상세")).to_be_visible()
                expect(page.get_by_text("테스트 도서")).to_be_visible()
                book_id = page.url.rstrip("/").split("/")[-1]

                # 로그아웃 전 유효 세션 쿠키 저장
                revoked_cookies = [
                    c for c in context.cookies() if c["name"] == SESSION_COOKIE
                ]
                assert len(revoked_cookies) == 1

                # 로그아웃으로 세션 종료
                page.get_by_role("button", name="로그아웃").click()
                expect(page).to_have_url(f"{base_url}/login")
                expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                assert not any(
                    c["name"] == SESSION_COOKIE for c in context.cookies()
                )

                # 종료된 세션 쿠키를 다시 설정해 보호 화면 재접근 시도
                context.add_cookies(revoked_cookies)

                protected_paths = (
                    "/",
                    "/books/new",
                    f"/books/{book_id}",
                    f"/books/{book_id}/edit",
                )
                for path in protected_paths:
                    with page.expect_response(
                        lambda res: res.url == f"{base_url}/api/auth/me"
                    ) as me_resp:
                        page.goto(f"{base_url}{path}")
                    assert me_resp.value.status == 401
                    expect(page).to_have_url(f"{base_url}/login")
                    expect(page.get_by_role("heading", name="로그인")).to_be_visible()
                    expect(page.get_by_text(MSG_LOGIN_REQUIRED)).to_be_visible()
                    expect(page.get_by_role("heading", name="내 도서 목록")).not_to_be_visible()
                    expect(page.get_by_role("heading", name="도서 등록")).not_to_be_visible()
                    expect(page.get_by_role("heading", name="도서 상세")).not_to_be_visible()
                    expect(page.get_by_role("heading", name="도서 수정")).not_to_be_visible()

                # 동일하게 종료된 세션 쿠키가 남아 있는 상태에서 보호 API도 401 거부
                api_books = context.request.get(f"{base_url}/api/books")
                assert api_books.status == 401
                assert api_books.json()["detail"] == MSG_LOGIN_REQUIRED

                api_detail = context.request.get(f"{base_url}/api/books/{book_id}")
                assert api_detail.status == 401
                assert api_detail.json()["detail"] == MSG_LOGIN_REQUIRED
            finally:
                context.close()
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        db.get_engine().dispose()
