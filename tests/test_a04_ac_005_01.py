from datetime import timedelta

from sqlalchemy import select

from app import db
from app.db import Book, utcnow


def test_AC_005_01_list_owner_books_sorted(make_user):
    owner = make_user("alice01")
    other = make_user("bobbob1")

    other_book = other.create_book("타인 도서", "다른 저자", 150)
    b1 = owner.create_book("첫 번째 책", "저자1", 100)
    b2 = owner.create_book("두 번째 책", "저자2", 200)
    b3 = owner.create_book("세 번째 책", "저자3", 300)

    owner_resp = owner.get("/api/books")
    assert owner_resp.status_code == 200
    owner_items = owner_resp.json()["items"]
    owner_ids = [item["id"] for item in owner_items]
    assert set(owner_ids) == {b1["id"], b2["id"], b3["id"]}
    assert other_book["id"] not in owner_ids
    assert owner_ids == [b3["id"], b2["id"], b1["id"]]

    other_resp = other.get("/api/books")
    assert other_resp.status_code == 200
    assert [item["id"] for item in other_resp.json()["items"]] == [other_book["id"]]

    # b1을 수정하면 updated_at이 가장 최신이 되어 목록 맨 앞으로 이동한다.
    update_resp = owner.put(f"/api/books/{b1['id']}/progress", {"pages_read": 10})
    assert update_resp.status_code == 200
    after_update_ids = [item["id"] for item in owner.get("/api/books").json()["items"]]
    assert after_update_ids[0] == b1["id"]
    assert other_book["id"] not in after_update_ids

    # 수정 시각 내림차순, 동일 시각이면 도서 ID 내림차순 검증
    older_time = utcnow() + timedelta(days=1)
    newer_time = utcnow() + timedelta(days=2)
    with db.new_session() as session:
        rows = {
            row.id: row
            for row in session.scalars(
                select(Book).where(Book.owner_account_id == owner.account_id)
            )
        }
        rows[b1["id"]].updated_at = older_time
        rows[b3["id"]].updated_at = older_time
        rows[b2["id"]].updated_at = newer_time
        session.commit()

    sorted_resp = owner.get("/api/books")
    assert sorted_resp.status_code == 200
    sorted_ids = [item["id"] for item in sorted_resp.json()["items"]]
    assert sorted_ids == [b2["id"], b3["id"], b1["id"]]

    # 모든 도서의 수정 시각이 동일하면 도서 ID 내림차순으로 정렬한다.
    with db.new_session() as session:
        for row in session.scalars(
            select(Book).where(Book.owner_account_id == owner.account_id)
        ):
            row.updated_at = newer_time
        session.commit()

    tie_resp = owner.get("/api/books")
    assert tie_resp.status_code == 200
    tie_ids = [item["id"] for item in tie_resp.json()["items"]]
    assert tie_ids == sorted([b1["id"], b2["id"], b3["id"]], reverse=True)
    assert tie_ids == [b3["id"], b2["id"], b1["id"]]
    assert other_book["id"] not in tie_ids
