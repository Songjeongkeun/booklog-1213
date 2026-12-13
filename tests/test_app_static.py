from fastapi.testclient import TestClient

from app.main import create_app


def test_health_and_version(app, monkeypatch):
    c = TestClient(app)
    r = c.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    monkeypatch.setenv("GIT_SHA", "abc123")
    assert c.get("/version").json() == {"sha": "abc123"}


def test_AC_002_01_AC_005_02_spa_pages_served_from_same_server(tmp_path, app):
    # 로그인 후 이동하는 화면('/')과 SPA 경로가 index.html로 제공된다.
    static = tmp_path / "dist"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<!doctype html><div id='root'></div>", encoding="utf-8")
    (static / "assets" / "app.js").write_text("console.log('x')", encoding="utf-8")
    c = TestClient(create_app(static_dir=str(static)))

    for path in ("/", "/login", "/signup", "/books/new", "/books/1", "/books/1/edit"):
        r = c.get(path)
        assert r.status_code == 200, path
        assert "id='root'" in r.text
    assert "console.log" in c.get("/assets/app.js").text
    assert c.get("/health").json() == {"status": "ok"}


def test_api_paths_are_not_spa_fallback(tmp_path, app):
    static = tmp_path / "dist"
    static.mkdir()
    (static / "index.html").write_text("<html></html>", encoding="utf-8")
    c = TestClient(create_app(static_dir=str(static)))
    r = c.get("/api/unknown")
    assert r.status_code == 404
    assert "<html>" not in r.text
    assert c.get("/api/books").status_code == 401  # 실제 API는 그대로 동작


def test_static_path_traversal_is_not_served(tmp_path, app):
    static = tmp_path / "dist"
    static.mkdir()
    (static / "index.html").write_text("<html>index</html>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    c = TestClient(create_app(static_dir=str(static)))
    r = c.get("/..%2fsecret.txt")
    assert "secret" not in r.text
