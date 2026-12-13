from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_004_01_create_book_saves_ids(make_user):
    user = make_user("alice01")
    other = make_user("bob0001")

    first_res = user.post(
        "/api/books",
        {
            "id": 99999,
            "owner_account_id": other.account_id,
            "title": "  클린 코드  ",
            "author": "  로버트 마틴  ",
            "total_pages": 464,
        },
    )
    assert first_res.status_code == 201
    first = first_res.json()
    assert isinstance(first["id"], int) and first["id"] > 0
    assert first["id"] != 99999
    assert first["owner_account_id"] == user.account_id
    assert first["title"] == "클린 코드"
    assert first["author"] == "로버트 마틴"
    assert first["total_pages"] == 464
    assert first["pages_read"] == 0
    assert first["reading_status"] == "읽을 예정"

    second_res = user.post(
        "/api/books",
        {
            "title": "클린 코드",
            "author": "로버트 마틴",
            "total_pages": 464,
        },
    )
    assert second_res.status_code == 201
    second = second_res.json()
    assert second["id"] != first["id"]
    assert second["owner_account_id"] == user.account_id

    with db.new_session() as session:
        rows = session.scalars(select(Book).order_by(Book.id)).all()
        assert [(row.id, row.owner_account_id) for row in rows] == [
            (first["id"], user.account_id),
            (second["id"], user.account_id),
        ]

    detail_res = user.get(f"/api/books/{first['id']}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == first["id"]
    assert detail["owner_account_id"] == user.account_id
    assert detail["title"] == "클린 코드"
    assert detail["author"] == "로버트 마틴"
    assert detail["total_pages"] == 464
    assert other.get(f"/api/books/{first['id']}").status_code == 404
