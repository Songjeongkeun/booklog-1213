from datetime import timedelta

from sqlalchemy import select

from app import db
from app.db import Book, utcnow


def test_AC_005_01_list_only_own_books_sorted_desc(make_user):
    alice = make_user("alice01")
    bob = make_user("bobbob1")

    b1 = bob.create_book("밥의 도서 1", "저자B", 120)
    b2 = bob.create_book("밥의 도서 2", "저자B", 150)

    a1 = alice.create_book("앨리스 도서 1", "저자A", 100)
    a2 = alice.create_book("앨리스 도서 2", "저자A", 200)
    a3 = alice.create_book("앨리스 도서 3", "저자A", 300)

    alice_res = alice.get("/api/books")
    assert alice_res.status_code == 200
    alice_ids = [item["id"] for item in alice_res.json()["items"]]
    assert set(alice_ids) == {a1["id"], a2["id"], a3["id"]}
    assert b1["id"] not in alice_ids
    assert b2["id"] not in alice_ids

    bob_res = bob.get("/api/books")
    assert bob_res.status_code == 200
    bob_ids = [item["id"] for item in bob_res.json()["items"]]
    assert set(bob_ids) == {b1["id"], b2["id"]}
    assert alice.get(f"/api/books/{b1['id']}").status_code == 404

    base_time = utcnow() - timedelta(minutes=5)
    newer_time = base_time + timedelta(minutes=1)
    with db.new_session() as s:
        books = {
            row.id: row
            for row in s.scalars(
                select(Book).where(Book.owner_account_id == alice.account_id)
            )
        }
        books[a1["id"]].updated_at = newer_time
        books[a2["id"]].updated_at = base_time
        books[a3["id"]].updated_at = base_time
        s.commit()

    mixed_res = alice.get("/api/books")
    assert mixed_res.status_code == 200
    assert [item["id"] for item in mixed_res.json()["items"]] == [
        a1["id"],
        a3["id"],
        a2["id"],
    ]

    with db.new_session() as s:
        for row in s.scalars(
            select(Book).where(Book.owner_account_id == alice.account_id)
        ):
            row.updated_at = newer_time
        s.commit()

    tie_res = alice.get("/api/books")
    assert tie_res.status_code == 200
    assert [item["id"] for item in tie_res.json()["items"]] == [
        a3["id"],
        a2["id"],
        a1["id"],
    ]

    prog_res = alice.put(f"/api/books/{a1['id']}/progress", {"pages_read": 10})
    assert prog_res.status_code == 200

    updated_res = alice.get("/api/books")
    assert updated_res.status_code == 200
    assert [item["id"] for item in updated_res.json()["items"]] == [
        a1["id"],
        a3["id"],
        a2["id"],
    ]
