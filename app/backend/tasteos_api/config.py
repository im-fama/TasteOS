"""Runtime settings, all read from environment variables (12-factor style).

| Variable              | Default                         | Meaning                                              |
|-----------------------|---------------------------------|------------------------------------------------------|
| DATABASE_URL          | sqlite file next to the backend | SQLAlchemy URL. Docker uses Postgres.                |
| CATALOG_PATH          | bundled sample_recipes.json     | Recipe catalogue (.json / .csv / .parquet) from A.   |
| RECOMMENDER_BACKEND   | mock                            | mock | mlflow | python:<module>:<callable>           |
| MLFLOW_MODEL_URI      | models:/tasteos-recommender/Production | Used when RECOMMENDER_BACKEND=mlflow          |
| MODIFIER_BACKEND      | mock                            | mock | python:<module>:<callable>                    |
| SEED_DEMO             | true                            | Create the 3 demo personas on startup.               |
| CORS_ORIGINS          | http://localhost:5173           | Comma separated.                                     |
| APP_USER_ID_OFFSET    | 3000000000                      | Added to app user ids in the feedback export so they |
|                       |                                 | never collide with Food.com user ids.                |
| SECRET_KEY            | insecure dev value              | Signs session tokens. Set it in production!          |
| TOKEN_TTL_HOURS       | 168                             | Session lifetime.                                    |
| ADMIN_TOKEN           | unset                           | If set, GET /feedback/export requires header         |
|                       |                                 | X-Admin-Token (used by E's retrain job).             |
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG = Path(__file__).resolve().parent / "data" / "sample_recipes.json"
# Only for local dev/tests. Deployments MUST set SECRET_KEY (a warning is logged otherwise).
DEV_SECRET = "dev-insecure-secret-change-me"


def _bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'tasteos.db').as_posix()}"
    catalog_path: str = str(DEFAULT_CATALOG)
    recommender_backend: str = "mock"
    mlflow_model_uri: str = "models:/tasteos-recommender/Production"
    modifier_backend: str = "mock"
    seed_demo: bool = True
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173"])
    app_user_id_offset: int = 3_000_000_000
    secret_key: str = DEV_SECRET
    token_ttl_hours: int = 168
    admin_token: str | None = None

    @classmethod
    def from_env(cls) -> Settings:
        d = cls()
        return cls(
            database_url=os.getenv("DATABASE_URL", d.database_url),
            catalog_path=os.getenv("CATALOG_PATH", d.catalog_path),
            recommender_backend=os.getenv("RECOMMENDER_BACKEND", d.recommender_backend),
            mlflow_model_uri=os.getenv("MLFLOW_MODEL_URI", d.mlflow_model_uri),
            modifier_backend=os.getenv("MODIFIER_BACKEND", d.modifier_backend),
            seed_demo=_bool(os.getenv("SEED_DEMO"), d.seed_demo),
            cors_origins=[
                o.strip()
                for o in os.getenv("CORS_ORIGINS", ",".join(d.cors_origins)).split(",")
                if o.strip()
            ],
            app_user_id_offset=int(os.getenv("APP_USER_ID_OFFSET", d.app_user_id_offset)),
            secret_key=os.getenv("SECRET_KEY") or d.secret_key,
            token_ttl_hours=int(os.getenv("TOKEN_TTL_HOURS", d.token_ttl_hours)),
            admin_token=os.getenv("ADMIN_TOKEN") or None,
        )
