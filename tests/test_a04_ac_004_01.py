from sqlalchemy import select

from app import db
from app.db import Book


def test_AC_004_01_create_book_saves_id_and_owner_account_id(make_user):
    alice = make_user("alice01")
    bob = make_user("bob0001")

    res1 = alice.post(
        "/api/books",
        {
            "title": "클린 코드",
            "author": "로버트 마틴",
            "total_pages": 464,
            "owner_account_id": bob.account_id,
            "id": 9999,
        },
    )
    assert res1.status_code == 201
    book1 = res1.json()
    assert isinstance(book1["id"], int) and book1["id"] > 0
    assert book1["id"] != 9999
    assert book1["owner_account_id"] == alice.account_id
    assert book1["title"] == "클린 코드"
    assert book1["author"] == "로버트 마틴"
    assert book1["total_pages"] == 464
    assert book1["pages_read"] == 0
    assert book1["reading_status"] == "읽을 예정"
    assert book1["updated_at"]

    res2 = alice.post(
        "/api/books",
        {
            "title": "클린 코드",
            "author": "로버트 마틴",
            "total_pages": 464,
        },
    )
    assert res2.status_code == 201
    book2 = res2.json()
    assert isinstance(book2["id"], int) and book2["id"] > 0
    assert book2["id"] != book1["id"]
    assert book2["owner_account_id"] == alice.account_id

    with db.new_session() as session:
        rows = session.scalars(select(Book).order_by(Book.id)).all()
        assert len(rows) == 2
        assert rows[0].id == book1["id"]
        assert rows[0].owner_account_id == alice.account_id
        assert rows[1].id == book2["id"]
        assert rows[1].owner_account_id == alice.account_id

    detail = alice.get(f"/api/books/{book1['id']}")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["id"] == book1["id"]
    assert detail_body["owner_account_id"] == alice.account_id
    assert detail_body["title"] == "클린 코드"
    assert detail_body["author"] == "로버트 마틴"
    assert detail_body["total_pages"] == 464

    assert bob.get(f"/api/books/{book1['id']}").status_code == 404
