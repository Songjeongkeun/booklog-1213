from datetime import timedelta

from sqlalchemy import select

from app import db
from app.db import Book, utcnow


def test_AC_005_01_list_books_owner_only_and_sorted_by_updated_at_and_id_desc(
    make_user, client
):
    unauth = client.get("/api/books")
    assert unauth.status_code == 401

    alice = make_user("alice01")
    bob = make_user("bobbob1")

    bob_book_1 = bob.create_book("Bob First", "Bob Author", 120)
    alice_book_1 = alice.create_book("Alice First", "Alice Author", 100)
    alice_book_2 = alice.create_book("Alice Second", "Alice Author", 200)
    bob_book_2 = bob.create_book("Bob Second", "Bob Author", 150)
    alice_book_3 = alice.create_book("Alice Third", "Alice Author", 300)

    alice_res = alice.get("/api/books")
    assert alice_res.status_code == 200
    alice_items = alice_res.json()["items"]
    alice_ids = [item["id"] for item in alice_items]
    assert set(alice_ids) == {
        alice_book_1["id"],
        alice_book_2["id"],
        alice_book_3["id"],
    }
    assert bob_book_1["id"] not in alice_ids
    assert bob_book_2["id"] not in alice_ids
    assert alice_ids == [alice_book_3["id"], alice_book_2["id"], alice_book_1["id"]]

    bob_res = bob.get("/api/books")
    assert bob_res.status_code == 200
    bob_ids = [item["id"] for item in bob_res.json()["items"]]
    assert bob_ids == [bob_book_2["id"], bob_book_1["id"]]

    # 가장 먼저 만든 도서를 수정하면 수정 시각이 갱신되어 목록 맨 앞으로 이동한다.
    upd = alice.put(
        f"/api/books/{alice_book_1['id']}",
        {"title": "Alice First Updated", "author": "Alice Author", "total_pages": 110},
    )
    assert upd.status_code == 200
    alice_ids_after_update = [
        item["id"] for item in alice.get("/api/books").json()["items"]
    ]
    assert alice_ids_after_update == [
        alice_book_1["id"],
        alice_book_3["id"],
        alice_book_2["id"],
    ]

    # 진행 상태를 변경해도 수정 시각이 갱신되어 목록 맨 앞으로 이동한다.
    prog = alice.put(f"/api/books/{alice_book_2['id']}/progress", {"pages_read": 50})
    assert prog.status_code == 200
    alice_ids_after_progress = [
        item["id"] for item in alice.get("/api/books").json()["items"]
    ]
    assert alice_ids_after_progress == [
        alice_book_2["id"],
        alice_book_1["id"],
        alice_book_3["id"],
    ]

    # 수정 시각이 동일한 경우 도서 ID 내림차순으로 정렬한다.
    t_older = utcnow() + timedelta(days=1)
    t_newer = t_older + timedelta(minutes=5)
    with db.new_session() as s:
        rows = {
            row.id: row
            for row in s.scalars(
                select(Book).where(Book.owner_account_id == alice.account_id)
            )
        }
        rows[alice_book_1["id"]].updated_at = t_older
        rows[alice_book_3["id"]].updated_at = t_older
        rows[alice_book_2["id"]].updated_at = t_newer
        s.commit()

    tie_res = alice.get("/api/books")
    assert tie_res.status_code == 200
    tie_ids = [item["id"] for item in tie_res.json()["items"]]
    assert tie_ids == [
        alice_book_2["id"],
        alice_book_3["id"],
        alice_book_1["id"],
    ]

    # 모든 도서의 수정 시각이 동일하면 전체가 ID 내림차순으로 정렬된다.
    t_same = t_newer + timedelta(minutes=5)
    with db.new_session() as s:
        for row in s.scalars(
            select(Book).where(Book.owner_account_id == alice.account_id)
        ):
            row.updated_at = t_same
        s.commit()

    all_same_res = alice.get("/api/books")
    assert all_same_res.status_code == 200
    all_same_ids = [item["id"] for item in all_same_res.json()["items"]]
    assert all_same_ids == sorted(
        [alice_book_1["id"], alice_book_2["id"], alice_book_3["id"]],
        reverse=True,
    )
