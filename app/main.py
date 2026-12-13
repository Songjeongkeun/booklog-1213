import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import MSG_INVALID, MSG_LOGIN_FAILED, MSG_SAVE_FAILED, load_settings
from app.db import init_db
from app.routers import auth, books


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    print("BookLog 서버가 시작되었습니다: http://localhost:8000", flush=True)
    yield


def create_app(static_dir: Optional[str] = None) -> FastAPI:
    app = FastAPI(title="BookLog", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, _exc: RequestValidationError):
        if request.url.path == "/api/auth/login":
            # 로그인은 형식 위반도 계정 존재 여부를 알리지 않는 동일 401
            return JSONResponse(status_code=401, content={"detail": MSG_LOGIN_FAILED})
        return JSONResponse(status_code=422, content={"detail": MSG_INVALID})

    @app.exception_handler(SQLAlchemyError)
    async def _db_error_handler(_request: Request, _exc: SQLAlchemyError):
        # 요청 단위 세션은 닫히면서 롤백되어 이전 확정 데이터가 유지된다.
        return JSONResponse(status_code=500, content={"detail": MSG_SAVE_FAILED})

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/version")
    def version():
        return {"sha": os.environ.get("GIT_SHA", load_settings().git_sha)}

    app.include_router(auth.router)
    app.include_router(books.router)

    root = Path(static_dir or load_settings().static_dir)

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        # /api 아래 미정의 경로는 SPA 폴백하지 않는다.
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        index = root / "index.html"
        if not index.is_file():
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        if full_path:
            candidate = (root / full_path).resolve()
            if candidate.is_file() and candidate.is_relative_to(root.resolve()):
                return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
