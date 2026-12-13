import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import db
from app.main import create_app

ROOT_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT_DIR / "frontend" / "dist"


class _ThreadServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _ensure_frontend_built() -> Path:
    if not (DIST_DIR / "index.html").is_file():
        subprocess.run(["npm", "run", "build"], cwd=ROOT_DIR / "frontend", check=True)
    return DIST_DIR


def _wait_for_server(base_url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            res = httpx.get(f"{base_url}/health", timeout=1.0)
            if res.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise RuntimeError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")


def test_AC_007_02_cancel_delete_keeps_book_data(tmp_path, monkeypatch):
    static_dir = _ensure_frontend_built()
    monkeypatch.setenv("DB_PATH", str(tmp_path / "e2e.db"))
    db.configure()
    db.init_db()

    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    fastapi_app = create_app(static_dir=str(static_dir))
    server = _ThreadServer(
        uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        _wait_for_server(base_url)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context()
                page = context.new_page()

                # 회원가입 후 로그인하여 도서 목록 화면으로 이동한다.
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")

                # 도서를 등록하고 독서 진행 상태를 저장한다.
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.get_by_label("제목").fill("테스트 도서")
                page.get_by_label("저자").fill("테스트 저자")
                page.get_by_label("전체 페이지 수").fill("200")
                page.get_by_role("button", name="저장").click()
                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))

                book_url = page.url
                book_id = book_url.rsplit("/", 1)[-1]

                page.get_by_label("읽은 페이지 수 입력").fill("50")
                page.get_by_role("button", name="진행 상태 저장").click()
                expect(page.locator("dl.detail")).to_contain_text("50")
                expect(page.locator("dl.detail")).to_contain_text("읽는 중")

                # 삭제 확인 대화상자에서 '삭제 취소'를 선택하면 API 호출 없이 데이터가 유지된다.
                delete_requests = []
                page.on(
                    "request",
                    lambda req: delete_requests.append(req.url)
                    if req.method == "DELETE" and "/api/books/" in req.url
                    else None,
                )

                page.get_by_role("button", name="삭제", exact=True).click()
                dialog = page.get_by_role("dialog")
                expect(dialog).to_be_visible()
                expect(dialog).to_contain_text("이 도서를 삭제하시겠습니까?")
                dialog.get_by_role("button", name="삭제 취소").click()

                expect(dialog).to_be_hidden()
                assert delete_requests == []
                expect(page).to_have_url(book_url)
                expect(page.locator("dl.detail")).to_contain_text("테스트 도서")
                expect(page.locator("dl.detail")).to_contain_text("테스트 저자")
                expect(page.locator("dl.detail")).to_contain_text("200")
                expect(page.locator("dl.detail")).to_contain_text("50")
                expect(page.locator("dl.detail")).to_contain_text("읽는 중")

                # 새로고침 및 목록 이동 후에도 도서와 진행 데이터가 그대로 유지된다.
                page.reload()
                expect(page.locator("dl.detail")).to_contain_text("테스트 도서")
                expect(page.locator("dl.detail")).to_contain_text("50")
                expect(page.locator("dl.detail")).to_contain_text("읽는 중")

                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.locator(".book-list")).to_contain_text("테스트 도서")
                page.get_by_role("link", name=re.compile("테스트 도서")).click()
                expect(page).to_have_url(book_url)

                # 삭제 전 다른 탭에 수정 화면을 열어 두어 삭제 후 변경 시도를 검증한다.
                stale_edit_page = context.new_page()
                stale_edit_page.goto(f"{base_url}/books/{book_id}/edit")
                expect(stale_edit_page.get_by_label("제목")).to_have_value("테스트 도서")

                # 삭제 확인 후 목록에서 제거된다.
                page.get_by_role("button", name="삭제", exact=True).click()
                expect(page.get_by_role("dialog")).to_be_visible()
                page.get_by_role("dialog").get_by_role("button", name="삭제 확인").click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_text("등록된 도서가 없습니다.")).to_be_visible()

                # 삭제된 도서는 상세 화면과 수정 화면에서 다시 조회할 수 없다.
                page.goto(book_url)
                expect(page.get_by_role("alert")).to_have_text("해당 도서를 찾을 수 없습니다.")
                expect(page.locator("dl.detail")).to_have_count(0)
                expect(page.get_by_role("button", name="수정")).to_have_count(0)
                expect(page.get_by_role("button", name="삭제", exact=True)).to_have_count(0)

                page.goto(f"{base_url}/books/{book_id}/edit")
                expect(page.get_by_role("alert")).to_have_text("해당 도서를 찾을 수 없습니다.")
                expect(page.get_by_role("button", name="저장")).to_have_count(0)

                # 이미 열려 있던 수정 화면에서도 삭제된 도서를 변경할 수 없다.
                stale_edit_page.get_by_label("제목").fill("변경 시도")
                stale_edit_page.get_by_role("button", name="저장").click()
                expect(stale_edit_page.get_by_role("alert")).to_have_text(
                    "해당 도서를 찾을 수 없습니다."
                )
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
