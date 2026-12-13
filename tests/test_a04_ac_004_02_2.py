import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _ensure_frontend_built() -> Path:
    dist_dir = ROOT_DIR / "frontend" / "dist"
    if not (dist_dir / "index.html").is_file():
        subprocess.run(
            ["npm", "run", "build"],
            cwd=str(ROOT_DIR / "frontend"),
            check=True,
        )
    return dist_dir


def _wait_for_server(base_url: str, proc: subprocess.Popen) -> None:
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"서버가 조기 종료되었습니다 (code={proc.returncode})")
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.1)
    raise TimeoutError("테스트 서버가 제한 시간 내에 시작되지 않았습니다.")


def test_AC_004_02_new_book_displays_initial_status(tmp_path):
    dist_dir = _ensure_frontend_built()
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env["DB_PATH"] = str(tmp_path / "e2e_booklog.db")
    env["STATIC_DIR"] = str(dist_dir)

    server = subprocess.Popen(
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
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    try:
        _wait_for_server(base_url, server)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()

            try:
                # 회원가입 후 로그인
                page.goto(f"{base_url}/signup")
                page.locator("#signup-id").fill("reader01")
                page.locator("#signup-pw").fill("password1")
                page.get_by_role("button", name="가입").click()
                expect(page).to_have_url(f"{base_url}/login")

                page.locator("#login-id").fill("reader01")
                page.locator("#login-pw").fill("password1")
                page.get_by_role("button", name="로그인").click()
                expect(page).to_have_url(f"{base_url}/")

                # 도서 등록 화면으로 이동해 신규 도서 등록
                page.get_by_role("button", name="도서 등록").click()
                expect(page).to_have_url(f"{base_url}/books/new")

                page.locator("#book-title").fill("신규 도서 테스트")
                page.locator("#book-author").fill("홍길동")
                page.locator("#book-total").fill("320")
                page.get_by_role("button", name="저장").click()

                # 상세 화면에서 읽은 페이지 수 0과 독서 상태 '읽을 예정' 확인
                expect(page).to_have_url(re.compile(rf"^{re.escape(base_url)}/books/\d+$"))
                expect(page.locator("h1")).to_have_text("도서 상세")
                expect(page.locator("dl.detail dt:has-text('읽은 페이지 수') + dd")).to_have_text("0")
                expect(page.locator("#pages-read")).to_have_value("0")
                expect(page.locator("dl.detail dt:has-text('독서 상태') + dd .badge")).to_have_text(
                    "읽을 예정"
                )

                # 목록 화면에서도 독서 상태 '읽을 예정' 표시 확인
                page.get_by_role("button", name="목록").click()
                expect(page).to_have_url(f"{base_url}/")
                book_item = page.locator("li.book-item", has_text="신규 도서 테스트")
                expect(book_item).to_be_visible()
                expect(book_item.locator(".badge")).to_have_text("읽을 예정")
            finally:
                context.close()
                browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
        if server.stderr is not None:
            server.stderr.close()
