import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import sync_playwright

from app import db
from app.config import ROOT_DIR
from app.main import create_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ensure_frontend_dist() -> Path:
    static_dir = Path(ROOT_DIR) / "frontend" / "dist"
    if not (static_dir / "index.html").is_file():
        frontend_dir = Path(ROOT_DIR) / "frontend"
        if not (frontend_dir / "node_modules").is_dir():
            subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    return static_dir


def test_AC_007_02_cancel_delete_keeps_book(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test_e2e.db"))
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
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                res = httpx.get(f"{base_url}/health", timeout=0.5)
                if res.status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            raise RuntimeError("테스트 서버가 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                context = browser.new_context()
                page = context.new_page()

                # 회원가입 후 로그인
                page.goto(f"{base_url}/signup")
                page.fill("#signup-id", "alice01")
                page.fill("#signup-pw", "password1")
                page.get_by_role("button", name="가입").click()
                page.wait_for_url(f"{base_url}/login")

                page.fill("#login-id", "alice01")
                page.fill("#login-pw", "password1")
                page.get_by_role("button", name="로그인").click()
                page.wait_for_url(f"{base_url}/")
                assert page.get_by_test_id("login-id").inner_text() == "alice01"

                # 도서 등록 및 독서 진행 저장
                page.get_by_role("button", name="도서 등록").click()
                page.wait_for_url(f"{base_url}/books/new")
                page.fill("#book-title", "클린 코드")
                page.fill("#book-author", "로버트 마틴")
                page.fill("#book-total", "464")
                page.get_by_role("button", name="저장").click()
                page.wait_for_url(re.compile(r"/books/\d+$"))

                book_url = page.url
                book_id = book_url.rstrip("/").split("/")[-1]

                page.fill("#pages-read", "100")
                page.get_by_role("button", name="진행 상태 저장").click()
                page.locator(".badge", has_text="읽는 중").wait_for()

                # 삭제 취소 시 DELETE API 호출 없이 데이터가 유지된다
                delete_requests = []
                page.on(
                    "request",
                    lambda req: delete_requests.append(req)
                    if req.method == "DELETE" and f"/api/books/{book_id}" in req.url
                    else None,
                )

                page.get_by_role("button", name="삭제", exact=True).click()
                dialog = page.get_by_role("dialog")
                dialog.wait_for(state="visible")
                assert "이 도서를 삭제하시겠습니까?" in dialog.inner_text()

                dialog.get_by_role("button", name="삭제 취소").click()
                dialog.wait_for(state="hidden")

                assert delete_requests == []
                assert page.url == book_url
                detail_text = page.locator("dl.detail").inner_text()
                assert "클린 코드" in detail_text
                assert "로버트 마틴" in detail_text
                assert "464" in detail_text
                assert "100" in detail_text
                assert "읽는 중" in detail_text

                # 새로고침 및 목록 이동 후에도 도서가 유지된다
                page.reload()
                page.locator("dl.detail").wait_for()
                assert "클린 코드" in page.locator("dl.detail").inner_text()

                page.get_by_role("button", name="목록").click()
                page.wait_for_url(f"{base_url}/")
                page.locator(".book-list").get_by_text("클린 코드").wait_for()

                # 삭제 확인 후 도서가 영구 삭제된다
                page.locator(".book-list").get_by_text("클린 코드").click()
                page.wait_for_url(book_url)

                page.get_by_role("button", name="삭제", exact=True).click()
                dialog = page.get_by_role("dialog")
                dialog.wait_for(state="visible")
                dialog.get_by_role("button", name="삭제 확인").click()

                page.wait_for_url(f"{base_url}/")
                page.get_by_text("등록된 도서가 없습니다.").wait_for()
                assert page.locator(".book-item").count() == 0

                # 삭제된 도서 상세/수정 화면 접근 시 조회·변경 불가
                page.goto(book_url)
                alert = page.get_by_role("alert")
                alert.wait_for()
                assert "해당 도서를 찾을 수 없습니다." in alert.inner_text()
                assert page.locator("#pages-read").count() == 0
                assert page.get_by_role("button", name="수정").count() == 0

                page.goto(f"{book_url}/edit")
                edit_alert = page.get_by_role("alert")
                edit_alert.wait_for()
                assert "해당 도서를 찾을 수 없습니다." in edit_alert.inner_text()
                assert page.get_by_role("button", name="저장").count() == 0

                # 삭제된 도서는 API로도 다시 조회하거나 변경할 수 없다
                me_res = page.request.get(f"{base_url}/api/auth/me")
                assert me_res.status == 200
                csrf_token = me_res.json()["csrf_token"]
                headers = {"Origin": base_url, "X-CSRF-Token": csrf_token}

                assert page.request.get(f"{base_url}/api/books/{book_id}").status == 404
                assert (
                    page.request.put(
                        f"{base_url}/api/books/{book_id}",
                        data={"title": "변경 제목", "author": "변경 저자", "total_pages": 200},
                        headers=headers,
                    ).status
                    == 404
                )
                assert (
                    page.request.put(
                        f"{base_url}/api/books/{book_id}/progress",
                        data={"pages_read": 50},
                        headers=headers,
                    ).status
                    == 404
                )
                assert (
                    page.request.delete(
                        f"{base_url}/api/books/{book_id}",
                        headers=headers,
                    ).status
                    == 404
                )
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
