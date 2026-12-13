import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app

ORIGIN = "http://testserver"
PASSWORD = "password1"


class User:
    """한 브라우저(쿠키 저장소)를 흉내 내는 헬퍼. 모든 요청에 Origin을 붙인다."""

    def __init__(self, app, login_id: str = "alice01"):
        self.client = TestClient(app)
        self.login_id = login_id
        self.csrf = None
        self.account_id = None

    def signup(self, password: str = PASSWORD):
        r = self.client.post(
            "/api/auth/signup",
            json={"login_id": self.login_id, "password": password},
            headers={"Origin": ORIGIN},
        )
        if r.status_code == 201:
            self.account_id = r.json()["id"]
        return r

    def login(self, password: str = PASSWORD):
        r = self.client.post(
            "/api/auth/login",
            json={"login_id": self.login_id, "password": password},
            headers={"Origin": ORIGIN},
        )
        if r.status_code == 200:
            self.csrf = r.json()["csrf_token"]
        return r

    def headers(self, csrf: bool = True, extra=None):
        h = {"Origin": ORIGIN}
        if csrf and self.csrf:
            h["X-CSRF-Token"] = self.csrf
        if extra:
            h.update(extra)
        return h

    def get(self, path):
        return self.client.get(path)

    def post(self, path, json=None, **kw):
        return self.client.post(path, json=json, headers=self.headers(**kw))

    def put(self, path, json=None, **kw):
        return self.client.put(path, json=json, headers=self.headers(**kw))

    def delete(self, path, **kw):
        return self.client.delete(path, headers=self.headers(**kw))

    def create_book(self, title="책 제목", author="저자", total_pages=100):
        r = self.post(
            "/api/books",
            {"title": title, "author": author, "total_pages": total_pages},
        )
        assert r.status_code == 201, r.text
        return r.json()


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.configure()
    db.init_db()
    yield create_app(static_dir=str(tmp_path / "no-static"))
    db.get_engine().dispose()


@pytest.fixture
def client(app):
    """Origin 헤더가 없는 원시 클라이언트."""
    return TestClient(app)


@pytest.fixture
def make_user(app):
    """가입과 로그인까지 마친 사용자를 만든다."""

    def _make(login_id: str = "alice01") -> User:
        user = User(app, login_id)
        assert user.signup().status_code == 201
        assert user.login().status_code == 200
        return user

    return _make


@pytest.fixture
def new_user(app):
    """가입하지 않은 사용자 객체."""

    def _make(login_id: str = "alice01") -> User:
        return User(app, login_id)

    return _make
