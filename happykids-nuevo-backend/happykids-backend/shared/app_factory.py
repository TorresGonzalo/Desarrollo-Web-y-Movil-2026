"""Fábrica común de aplicaciones FastAPI con correlación, manejo de errores y /health."""
import logging
import time
import uuid
from typing import Awaitable, Callable, Optional
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .errors import AppError
from .logging import correlation_id_ctx, setup_logging


def create_service_app(
    *,
    title: str,
    service_name: str,
    version: str = "2.0.0",
    log_level: str = "INFO",
    lifespan=None,
    health_checks: Optional[dict[str, Callable[[], Awaitable[bool]]]] = None,
    docs_enabled: bool = False,
) -> tuple[FastAPI, logging.Logger]:
    logger = setup_logging(service_name, log_level)

    app = FastAPI(
        title=title,
        version=version,
        lifespan=lifespan,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    @app.middleware("http")
    async def correlation_and_logging_middleware(request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        token = correlation_id_ctx.set(corr_id)
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Correlation-Id"] = corr_id
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            logger.info(
                "request",
                extra={
                    "extra_data": {
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "ms": elapsed_ms,
                        "caller": getattr(request.state, "caller_service", None),
                    }
                },
            )
            return response
        finally:
            correlation_id_ctx.reset(token)

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={"error": {"code": "VALIDATION_ERROR", "message": "Datos de entrada inválidos", "details": exc.errors()}},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_error", extra={"extra_data": {"error_type": type(exc).__name__}})
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR", "message": "Error interno del servidor"}},
        )

    @app.get("/health", tags=["Sistema"])
    async def health():
        checks_result: dict[str, str] = {}
        all_ok = True
        if health_checks:
            for name, fn in health_checks.items():
                ok = await fn()
                checks_result[name] = "ok" if ok else "fail"
                if not ok:
                    all_ok = False
        status_code = 200 if all_ok else 503
        return JSONResponse(
            status_code=status_code,
            content={"status": "ok" if all_ok else "degraded", "service": service_name, "checks": checks_result},
        )

    return app, logger