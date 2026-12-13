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


class _QuietServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _ensure_frontend_built() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    static_dir = Path(os.environ.get("STATIC_DIR", str(root_dir / "frontend" / "dist")))
    if not (static_dir / "index.html").is_file():
        frontend_dir = root_dir / "frontend"
        if (frontend_dir / "package.json").is_file():
            if not (frontend_dir / "node_modules").is_dir():
                subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)
            subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)
    assert (static_dir / "index.html").is_file(), f"프론트엔드 빌드 파일이 없습니다: {static_dir}"
    return static_dir


def test_AC_007_01_delete_confirmation_deletes_and_redirects_to_list(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()

    static_dir = _ensure_frontend_built()
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(
        create_app(static_dir=str(static_dir)),
        host="127.0.0.1",
        port=port,
        log_level="warning",
    )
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
                time.sleep(0.1)
        else:
            raise AssertionError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            try:
                # 회원가입 후 로그인
                page.goto(f"{base_url}/signup")
                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="가입", exact=True).click()
                expect(page).to_have_url(f"{base_url}/login")

                page.get_by_label("아이디").fill("alice01")
                page.get_by_label("비밀번호").fill("password1")
                page.get_by_role("button", name="로그인", exact=True).click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()

                # 도서 등록
                page.get_by_role("button", name="도서 등록", exact=True).click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.get_by_label("제목").fill("테스트 도서")
                page.get_by_label("저자").fill("테스트 저자")
                page.get_by_label("전체 페이지 수").fill("200")
                page.get_by_role("button", name="저장", exact=True).click()

                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                book_id = int(page.url.rstrip("/").split("/")[-1])

                # 독서 진행 정보 저장
                page.get_by_label("읽은 페이지 수 입력").fill("45")
                page.get_by_role("button", name="진행 상태 저장", exact=True).click()
                expect(page.locator("dl.detail")).to_contain_text("45")
                expect(page.locator(".badge")).to_have_text("읽는 중")

                # 상세 화면에서 삭제 버튼 클릭 -> 삭제 확인 대화상자 표시
                page.get_by_role("button", name="삭제", exact=True).click()
                dialog = page.get_by_role("dialog")
                expect(dialog).to_be_visible()
                expect(dialog).to_contain_text("삭제하면 도서와 독서 진행 정보가 영구 삭제됩니다.")

                # 삭제 확인 후 목록으로 이동 및 영구 삭제 검증
                with page.expect_response(
                    lambda res: res.url == f"{base_url}/api/books/{book_id}"
                    and res.request.method == "DELETE"
                ) as delete_response:
                    dialog.get_by_role("button", name="삭제 확인", exact=True).click()
                assert delete_response.value.status == 204

                expect(page).to_have_url(f"{base_url}/")
                expect(page.get_by_role("heading", name="내 도서 목록")).to_be_visible()
                expect(page.locator(".empty")).to_have_text("등록된 도서가 없습니다.")
                expect(page.get_by_text("테스트 도서")).to_have_count(0)

                # 새로고침 후에도 삭제 유지 및 상세 직접 접근 시 404 안내 확인
                page.reload()
                expect(page.locator(".empty")).to_have_text("등록된 도서가 없습니다.")

                page.goto(f"{base_url}/books/{book_id}")
                expect(page.get_by_role("alert")).to_have_text("해당 도서를 찾을 수 없습니다.")
            finally:
                context.close()
                browser.close()

        # DB에서도 도서와 독서 진행 정보가 영구 삭제되었는지 확인
        with db.new_session() as s:
            assert s.scalar(select(Book).where(Book.id == book_id)) is None
            assert s.scalars(select(Book)).all() == []
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        db.get_engine().dispose()
