import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select

from app.api import router
from app.config import get_settings
from app.database import SessionFactory, create_schema
from app.errors import AppError, app_error_handler
from app.ingestion import ingest_transcripts
from app.logging import configure_logging, logger
from app.models import TranscriptChunk

settings = get_settings()
configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await create_schema()
    if settings.auto_ingest:
        try:
            async with SessionFactory() as db:
                count = await db.scalar(select(func.count()).select_from(TranscriptChunk))
                if not count:
                    await ingest_transcripts(db, settings, settings.auto_ingest_limit or None)
        except Exception as error:
            logger.error("automatic_ingestion_failed", error=str(error), retryable=True)
    yield


app = FastAPI(
    title="Lenny Growth Assistant API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Admin-Token", "X-Request-ID"],
)
app.add_exception_handler(AppError, app_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "validation_error",
                "message": "The request did not match the API contract.",
                "retryable": False,
                "request_id": getattr(request.state, "request_id", None),
                "details": {"issues": error.errors()},
            }
        },
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, error: Exception) -> JSONResponse:
    logger.exception(
        "unhandled_request_error",
        request_id=getattr(request.state, "request_id", None),
        path=request.url.path,
        error=str(error),
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "internal_error",
                "message": "An unexpected server error occurred.",
                "retryable": True,
                "request_id": getattr(request.state, "request_id", None),
                "details": {},
            }
        },
    )


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = int((time.perf_counter() - started) * 1000)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_completed",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=duration_ms,
    )
    return response


app.include_router(router)
