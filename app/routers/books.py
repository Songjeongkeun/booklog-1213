from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Response
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import MSG_BOOK_NOT_FOUND, MSG_INVALID
from app.db import AuthSession, Book, get_db, utcnow
from app.deps import authed_write, get_current_session
from app.reading import compute_reading_status
from app.schemas import BookInput, ProgressInput

router = APIRouter(prefix="/api/books", tags=["books"])


def _iso(dt) -> str:
    return dt.isoformat() + "Z"


def _list_item(book: Book) -> dict:
    return {
        "id": book.id,
        "title": book.title,
        "author": book.author,
        "total_pages": book.total_pages,
        "pages_read": book.pages_read,
        "reading_status": compute_reading_status(book.pages_read, book.total_pages),
        "updated_at": _iso(book.updated_at),
    }


def _detail(book: Book) -> dict:
    data = _list_item(book)
    data["owner_account_id"] = book.owner_account_id
    return data


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail=MSG_BOOK_NOT_FOUND)


def _get_owned(db: Session, session: AuthSession, book_id: str) -> Book:
    """본인 소유 도서만 조회한다. 타인·미존재·비정수 ID는 구별 없이 404."""
    if not (book_id.isascii() and book_id.isdigit() and len(book_id) <= 18):
        raise _not_found()
    bid = int(book_id)
    book = None
    if bid > 0:
        book = db.scalar(
            select(Book).where(
                Book.id == bid, Book.owner_account_id == session.account_id
            )
        )
    if book is None:
        raise _not_found()
    return book


def _validate(model: type[BaseModel], payload: Any):
    try:
        return model.model_validate(payload)
    except ValidationError:
        raise HTTPException(status_code=422, detail=MSG_INVALID)


@router.post("", status_code=201)
def create_book(
    payload: BookInput,
    session: AuthSession = Depends(authed_write),
    db: Session = Depends(get_db),
):
    now = utcnow()
    book = Book(
        owner_account_id=session.account_id,  # 소유자는 세션에서만 얻는다
        title=payload.title,
        author=payload.author,
        total_pages=payload.total_pages,
        pages_read=0,
        updated_at=now,
        created_at=now,
    )
    db.add(book)
    db.commit()
    return _detail(book)


@router.get("")
def list_books(
    session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    books = db.scalars(
        select(Book)
        .where(Book.owner_account_id == session.account_id)
        .order_by(Book.updated_at.desc(), Book.id.desc())
    ).all()
    return {"items": [_list_item(b) for b in books]}


@router.get("/{book_id}")
def get_book(
    book_id: str,
    session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    return _detail(_get_owned(db, session, book_id))


@router.put("/{book_id}")
def update_book(
    book_id: str,
    payload: Any = Body(default=None),
    session: AuthSession = Depends(authed_write),
    db: Session = Depends(get_db),
):
    # 소유권 확인을 입력 검증보다 먼저 수행한다.
    book = _get_owned(db, session, book_id)
    data = _validate(BookInput, payload)
    if data.total_pages < book.pages_read:
        raise HTTPException(status_code=422, detail=MSG_INVALID)
    book.title = data.title
    book.author = data.author
    book.total_pages = data.total_pages
    book.updated_at = utcnow()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=422, detail=MSG_INVALID)
    return _detail(book)


@router.delete("/{book_id}", status_code=204)
def delete_book(
    book_id: str,
    session: AuthSession = Depends(authed_write),
    db: Session = Depends(get_db),
):
    book = _get_owned(db, session, book_id)
    db.delete(book)
    db.commit()
    return Response(status_code=204)


@router.put("/{book_id}/progress")
def update_progress(
    book_id: str,
    payload: Any = Body(default=None),
    session: AuthSession = Depends(authed_write),
    db: Session = Depends(get_db),
):
    book = _get_owned(db, session, book_id)
    data = _validate(ProgressInput, payload)
    if data.pages_read > book.total_pages:
        raise HTTPException(status_code=422, detail=MSG_INVALID)
    if data.pages_read != book.pages_read:  # 값이 바뀐 경우에만 수정 시각 갱신
        book.pages_read = data.pages_read
        book.updated_at = utcnow()
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=422, detail=MSG_INVALID)
    return _detail(book)
