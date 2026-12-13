import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from app.config import ROOT_DIR, load_settings


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _is_healthy(base_url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url}/health", timeout=1) as resp:
            return resp.status == 200
    except Exception:
        return False


@contextmanager
def _running_app(tmp_path):
    external = os.environ.get("BASE_URL") or os.environ.get("APP_URL")
    if external:
        yield external.rstrip("/")
        return

    static_dir = Path(load_settings().static_dir)
    if not (static_dir / "index.html").is_file():
        if _is_healthy("http://localhost:8080"):
            yield "http://localhost:8080"
            return
        frontend_dir = ROOT_DIR / "frontend"
        if (frontend_dir / "package.json").is_file():
            if not (frontend_dir / "node_modules").is_dir():
                subprocess.run(["npm", "install"], cwd=str(frontend_dir), check=True)
            subprocess.run(["npm", "run", "build"], cwd=str(frontend_dir), check=True)

    if not (static_dir / "index.html").is_file():
        raise RuntimeError(
            f"Built frontend not found at {static_dir} and no server is running."
        )

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["DB_PATH"] = str(tmp_path / "playwright_ac_007_02.db")
    env["STATIC_DIR"] = str(static_dir)

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(ROOT_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                _out, err = proc.communicate()
                raise RuntimeError(
                    f"Server exited early ({proc.returncode}): {err.decode(errors='replace')}"
                )
            if _is_healthy(base_url):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("Timed out waiting for FastAPI server to start")
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def test_AC_007_02_cancel_delete_preserves_book_data(tmp_path):
    login_id = f"u{uuid.uuid4().hex[:10]}"
    password = "password1"
    title = "삭제 취소 테스트 도서"
    author = "테스트 저자"
    total_pages = "200"
    pages_read = "60"

    with _running_app(tmp_path) as base_url:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                context = browser.new_context()
                page = context.new_page()

                # 회원가입 및 로그인
                page.goto(f"{base_url}/signup")
                page.locator("#signup-id").fill(login_id)
                page.locator("#signup-pw").fill(password)
                page.get_by_role("button", name="가입", exact=True).click()
                expect(page).to_have_url(f"{base_url}/login")

                page.locator("#login-id").fill(login_id)
                page.locator("#login-pw").fill(password)
                page.get_by_role("button", name="로그인", exact=True).click()
                expect(page).to_have_url(f"{base_url}/")

                # 도서 등록 및 진행 상태 저장
                page.get_by_role("button", name="도서 등록", exact=True).click()
                expect(page).to_have_url(f"{base_url}/books/new")
                page.locator("#book-title").fill(title)
                page.locator("#book-author").fill(author)
                page.locator("#book-total").fill(total_pages)
                page.get_by_role("button", name="저장", exact=True).click()
                expect(page).to_have_url(
                    re.compile(rf"^{re.escape(base_url)}/books/\d+$")
                )
                detail_url = page.url
                book_id = detail_url.rstrip("/").split("/")[-1]

                page.locator("#pages-read").fill(pages_read)
                page.get_by_role("button", name="진행 상태 저장", exact=True).click()
                expect(page.locator("dl.detail")).to_contain_text(pages_read)
                expect(page.locator(".badge")).to_have_text("읽는 중")

                # 삭제 취소 시 DELETE API 호출 없이 도서 데이터 유지
                delete_requests = []

                def _track_delete(req):
                    if req.method == "DELETE" and f"/api/books/{book_id}" in req.url:
                        delete_requests.append(req.url)

                page.on("request", _track_delete)

                page.get_by_role("button", name="삭제", exact=True).click()
                dialog = page.get_by_role("dialog")
                expect(dialog).to_be_visible()
                expect(dialog).to_contain_text("이 도서를 삭제하시겠습니까?")
                dialog.get_by_role("button", name="삭제 취소", exact=True).click()
                expect(dialog).to_be_hidden()
                assert delete_requests == []

                detail = page.locator("dl.detail")
                expect(detail).to_contain_text(title)
                expect(detail).to_contain_text(author)
                expect(detail).to_contain_text(total_pages)
                expect(detail).to_contain_text(pages_read)
                expect(detail).to_contain_text("읽는 중")

                # 새로고침 및 목록 화면에서도 데이터 유지 확인
                page.reload()
                expect(page.locator("dl.detail")).to_contain_text(title)
                expect(page.locator("dl.detail")).to_contain_text(pages_read)
                expect(page.locator("dl.detail")).to_contain_text("읽는 중")

                page.get_by_role("button", name="목록", exact=True).click()
                expect(page).to_have_url(f"{base_url}/")
                book_link = page.locator(".book-item a", has_text=title)
                expect(book_link).to_be_visible()
                expect(book_link).to_contain_text(author)
                expect(book_link).to_contain_text("읽는 중")

                # 삭제 전 다른 탭에 상세/수정 화면을 열어 두어 삭제 후 변경 시도를 검증
                detail_tab = context.new_page()
                detail_tab.goto(detail_url)
                expect(detail_tab.locator("dl.detail")).to_contain_text(title)

                edit_tab = context.new_page()
                edit_tab.goto(f"{detail_url}/edit")
                expect(edit_tab.locator("#book-title")).to_have_value(title)

                # 삭제 확인 수행
                book_link.click()
                expect(page).to_have_url(detail_url)
                page.get_by_role("button", name="삭제", exact=True).click()
                dialog = page.get_by_role("dialog")
                expect(dialog).to_be_visible()
                dialog.get_by_role("button", name="삭제 확인", exact=True).click()
                expect(page).to_have_url(f"{base_url}/")
                expect(page.locator(".empty")).to_have_text("등록된 도서가 없습니다.")
                assert len(delete_requests) == 1

                # 삭제된 도서 재조회 불가 확인 (상세/수정 화면 진입)
                page.goto(detail_url)
                expect(page.get_by_role("alert")).to_have_text("해당 도서를 찾을 수 없습니다.")
                expect(page.locator("dl.detail")).to_have_count(0)
                expect(page.get_by_role("button", name="수정", exact=True)).to_have_count(0)
                expect(page.get_by_role("button", name="삭제", exact=True)).to_have_count(0)
                expect(
                    page.get_by_role("button", name="진행 상태 저장", exact=True)
                ).to_have_count(0)

                page.goto(f"{detail_url}/edit")
                expect(page.get_by_role("alert")).to_have_text("해당 도서를 찾을 수 없습니다.")
                expect(page.locator("#book-title")).to_have_count(0)
                expect(page.get_by_role("button", name="저장", exact=True)).to_have_count(0)

                # 이미 열려 있던 화면에서 진행 상태 변경 및 도서 정보 수정 불가 확인
                detail_tab.locator("#pages-read").fill("80")
                detail_tab.get_by_role("button", name="진행 상태 저장", exact=True).click()
                expect(detail_tab.get_by_role("alert")).to_have_text(
                    "해당 도서를 찾을 수 없습니다."
                )
                expect(detail_tab.locator("dl.detail")).to_have_count(0)

                edit_tab.locator("#book-title").fill("변경 시도 제목")
                edit_tab.get_by_role("button", name="저장", exact=True).click()
                expect(edit_tab.get_by_role("alert")).to_have_text(
                    "해당 도서를 찾을 수 없습니다."
                )
                expect(edit_tab.locator("#book-title")).to_have_count(0)
            finally:
                browser.close()
