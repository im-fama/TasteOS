"""FastAPI application factory.

Run locally (from app/backend):   uvicorn tasteos_api.main:app --reload
OpenAPI docs:                     http://localhost:8000/docs
"""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__, metrics
from .adapters.modifier import MockModifier, load_modifier
from .adapters.recommender import MockRecommender, load_recommender
from .catalog import Catalog
from .config import DEV_SECRET, Settings
from .db import Base, make_engine, make_sessionmaker
from .routes import router
from .seed import seed_demo

_STD_ATTRS = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    """One JSON object per line, with any `extra=` fields (request_id, ...)."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        payload.update({k: v for k, v in record.__dict__.items() if k not in _STD_ATTRS})
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)


log = logging.getLogger("tasteos.api")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        st = app.state
        st.settings = settings
        if settings.secret_key == DEV_SECRET:
            log.warning("SECRET_KEY not set: using the insecure development secret")
        st.engine = make_engine(settings.database_url)
        Base.metadata.create_all(st.engine)
        st.SessionLocal = make_sessionmaker(st.engine)
        st.catalog = Catalog.load_first(settings.catalog_path)
        st.recommender, st.recommender_error = load_recommender(
            settings.recommender_backend, st.catalog, settings.mlflow_model_uri
        )
        st.modifier, st.modifier_error = load_modifier(settings.modifier_backend)
        st.app_emits_llm_metrics = metrics.ensure_llm_metrics()
        st.fallback_recommender = MockRecommender(st.catalog)
        st.fallback_modifier = MockModifier()
        if settings.seed_demo:
            with st.SessionLocal() as db:
                seed_demo(db, st.catalog)
        log.info(
            "startup",
            extra={
                "recipes": len(st.catalog),
                "recommender": st.recommender.version,
                "modifier": st.modifier.version,
            },
        )
        yield
        st.engine.dispose()

    app = FastAPI(
        title="TasteOS API",
        version=__version__,
        description="Personalised recipe recommendations and modifications. Owner: D (Application).",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=False,
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def observe(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        request.state.request_id = rid
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            endpoint = getattr(request.scope.get("route"), "path", "unmatched")
            metrics.REQUESTS.labels(metrics.SERVICE, endpoint, request.method, "500").inc()
            log.exception("unhandled error", extra={"request_id": rid, "path": request.url.path})
            return JSONResponse(
                {"detail": "internal server error", "request_id": rid},
                status_code=500,
                headers={"X-Request-ID": rid},
            )
        elapsed = time.perf_counter() - start
        # route template (e.g. /recipes/{recipe_id}) keeps label cardinality bounded
        endpoint = getattr(request.scope.get("route"), "path", "unmatched")
        response.headers["X-Request-ID"] = rid
        if endpoint != "/metrics":
            metrics.REQUESTS.labels(
                metrics.SERVICE, endpoint, request.method, str(response.status_code)
            ).inc()
            metrics.LATENCY.labels(metrics.SERVICE, endpoint).observe(elapsed)
        if endpoint not in ("/metrics", "/health"):
            log.info(
                "request",
                extra={
                    "request_id": rid,
                    "method": request.method,
                    "route": endpoint,
                    "status": response.status_code,
                    "latency_ms": round(elapsed * 1000, 2),
                },
            )
        return response

    app.include_router(router)
    return app


configure_logging()
app = create_app()
