"""Pydantic 입력 스키마. 검증 실패는 전역 핸들러에서 422 '입력값을 확인해 주세요.'로 통일한다."""
import re
from typing import Annotated, Any

from pydantic import BaseModel, Field, StrictInt, StringConstraints, field_validator

_LOGIN_ID_RE = re.compile(r"[a-z0-9]{4,20}")

StrictStrField = Annotated[str, StringConstraints(strict=True)]
Title = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=100)
]
Author = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=80)
]


class SignupRequest(BaseModel):
    login_id: StrictStrField
    password: StrictStrField

    @field_validator("login_id")
    @classmethod
    def _check_login_id(cls, v: str) -> str:
        # 입력값을 임의로 변환하지 않는다(소문자 변환·공백 제거 없음).
        if not _LOGIN_ID_RE.fullmatch(v):
            raise ValueError("invalid login_id")
        return v

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        if not (8 <= len(v) <= 64) or any(ch.isspace() for ch in v):
            raise ValueError("invalid password")
        return v


class LoginRequest(BaseModel):
    """로그인은 형식 위반도 계정 존재 여부를 알리지 않도록 401로 처리하므로 느슨하게 받는다."""

    login_id: Any = None
    password: Any = None


class BookInput(BaseModel):
    title: Title
    author: Author
    total_pages: Annotated[StrictInt, Field(ge=1, le=10000)]


class ProgressInput(BaseModel):
    pages_read: Annotated[StrictInt, Field(ge=0)]
