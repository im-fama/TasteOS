"""Feedback export: feedback_events -> A's ingestion format. Closes the MLOps loop.

Output columns (CSV), a superset of Food.com RAW_interactions.csv
(user_id, recipe_id, date, rating, review) so A's ingestion can treat app
feedback exactly like the original interactions:

    user_id        app user id + APP_USER_ID_OFFSET (no clash with Food.com ids)
    recipe_id      catalogue recipe id
    date           YYYY-MM-DD (Food.com format)
    rating         1-5 for explicit ratings, empty for implicit events
    review         optional text
    event_type     rating | cooked | skip | click | modify | save
    timestamp      ISO-8601 UTC
    request_id     links the event to the /recommend call that produced it
    model_version  model that served the recommendation (for per-model eval)
    source         always "tasteos_app"

CLI (run from app/backend):
    python -m tasteos_api.export --out ../../data/feedback/feedback_export.csv [--since 2026-12-01]
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

from sqlalchemy import select
from sqlalchemy.orm import Session

COLUMNS = [
    "user_id",
    "recipe_id",
    "date",
    "rating",
    "review",
    "event_type",
    "timestamp",
    "request_id",
    "model_version",
    "source",
]


def export_feedback_rows(
    db: Session,
    since: datetime | None = None,
    user_id_offset: int = 3_000_000_000,
    event_types: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    from .db import FeedbackEvent

    q = select(FeedbackEvent).order_by(FeedbackEvent.created_at, FeedbackEvent.id)
    if since is not None:
        if since.tzinfo is None:
            since = since.replace(tzinfo=UTC)
        q = q.where(FeedbackEvent.created_at >= since)
    if event_types:
        q = q.where(FeedbackEvent.event_type.in_(list(event_types)))
    rows = []
    for ev in db.scalars(q):
        ts = ev.created_at if ev.created_at.tzinfo else ev.created_at.replace(tzinfo=UTC)
        rows.append(
            {
                "user_id": ev.user_id + user_id_offset,
                "recipe_id": ev.recipe_id,
                "date": ts.date().isoformat(),
                "rating": ev.rating if ev.rating is not None else "",
                "review": ev.review or "",
                "event_type": ev.event_type,
                "timestamp": ts.isoformat(),
                "request_id": ev.request_id or "",
                "model_version": ev.model_version or "",
                "source": "tasteos_app",
            }
        )
    return rows


def write_csv(rows: list[dict[str, Any]], fh: IO[str]) -> None:
    writer = csv.DictWriter(fh, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    from .config import Settings
    from .db import Base, make_engine, make_sessionmaker

    ap = argparse.ArgumentParser(description="Export TasteOS feedback events for retraining")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--since", type=datetime.fromisoformat, default=None)
    ap.add_argument("--event-types", nargs="*", default=None)
    args = ap.parse_args(argv)

    settings = Settings.from_env()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    with make_sessionmaker(engine)() as db:
        rows = export_feedback_rows(
            db,
            since=args.since,
            user_id_offset=settings.app_user_id_offset,
            event_types=args.event_types,
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as fh:
        write_csv(rows, fh)
    print(f"exported {len(rows)} feedback events -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
