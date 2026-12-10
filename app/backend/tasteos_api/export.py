"""Feedback export: feedback_events -> A's feedback-v1 CSV. Closes the MLOps loop.

Format owned by A: ``contracts/feedback_schema.md`` (checked by ``tasteos_data.feedback``).
Columns, in this order:

    event_id       "tasteos-<row id>-<created ms>": stable, so re-exporting the same event is
                   de-duplicated, and unique across databases (local, server), so exports
                   from different stacks never drop each other's events as duplicates
    user_id        "app_<user id>" (A maps it to an int id above every Food.com id)
    recipe_id      catalogue recipe id
    event_type     rating | click   (the only two A ingests; other app events are not exported)
    rating         1-5 for ratings, empty for clicks
    timestamp      ISO 8601 UTC, e.g. 2026-12-09T14:03:22Z
    diet           the user's main diet now: vegan > vegetarian > pescatarian > halal >
                   gluten_free > dairy_free, else none
    model_version  model that served the recommendation, if known

A's ingest fails the whole stage if more than 5% of rows are bad, so this module only writes
rows that pass A's rules (known event type, rating 1-5 on ratings).

CLI (run from app/backend), writes data/feedback/inbox/feedback_<YYYYmmdd_HHMMSS>.csv:
    python -m tasteos_api.export [--inbox ../../data/feedback/inbox] [--since 2026-12-01]
"""

from __future__ import annotations

import argparse
import csv
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

from sqlalchemy import select
from sqlalchemy.orm import Session

FEEDBACK_VERSION = "feedback-v1"
COLUMNS = [
    "event_id",
    "user_id",
    "recipe_id",
    "event_type",
    "rating",
    "timestamp",
    "diet",
    "model_version",
]
EXPORTED_EVENTS = ("rating", "click")
# app diet -> A's diet value, most restrictive first (A takes one diet per row)
_DIET_ORDER = [
    ("vegan", "vegan"),
    ("vegetarian", "vegetarian"),
    ("pescatarian", "pescatarian"),
    ("halal", "halal"),
    ("gluten-free", "gluten_free"),
    ("dairy-free", "dairy_free"),
]


def feedback_user_id(user_id: int) -> str:
    """How an app user is named in the export (A maps it to an int id on ingest)."""
    return f"app_{user_id}"


def main_diet(diets: list[str] | None) -> str:
    have = set(diets or [])
    return next((a for app, a in _DIET_ORDER if app in have), "none")


def export_filename(now: datetime | None = None) -> str:
    return f"feedback_{(now or datetime.now(UTC)):%Y%m%d_%H%M%S}.csv"


def export_feedback_rows(db: Session, since: datetime | None = None) -> list[dict[str, Any]]:
    from .db import FeedbackEvent, Profile

    q = (
        select(FeedbackEvent, Profile.diets)
        .outerjoin(Profile, Profile.user_id == FeedbackEvent.user_id)
        .where(FeedbackEvent.event_type.in_(EXPORTED_EVENTS))
        .order_by(FeedbackEvent.created_at, FeedbackEvent.id)
    )
    if since is not None:
        if since.tzinfo is None:
            since = since.replace(tzinfo=UTC)
        q = q.where(FeedbackEvent.created_at >= since)
    rows = []
    for ev, diets in db.execute(q):
        if ev.event_type == "rating" and ev.rating not in (1, 2, 3, 4, 5):
            continue
        ts = ev.created_at if ev.created_at.tzinfo else ev.created_at.replace(tzinfo=UTC)
        rows.append(
            {
                "event_id": f"tasteos-{ev.id}-{int(ts.timestamp() * 1000)}",
                "user_id": feedback_user_id(ev.user_id),
                "recipe_id": ev.recipe_id,
                "event_type": ev.event_type,
                "rating": ev.rating if ev.event_type == "rating" else "",
                "timestamp": ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "diet": main_diet(diets),
                "model_version": ev.model_version or "",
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

    ap = argparse.ArgumentParser(description="Export TasteOS feedback (feedback-v1) for A")
    ap.add_argument("--inbox", type=Path, default=Path("../../data/feedback/inbox"))
    ap.add_argument("--since", type=datetime.fromisoformat, default=None)
    args = ap.parse_args(argv)

    settings = Settings.from_env()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    with make_sessionmaker(engine)() as db:
        rows = export_feedback_rows(db, since=args.since)
    args.inbox.mkdir(parents=True, exist_ok=True)
    out = args.inbox / export_filename()
    with out.open("w", newline="", encoding="utf-8") as fh:
        write_csv(rows, fh)
    print(f"exported {len(rows)} feedback events ({FEEDBACK_VERSION}) -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
