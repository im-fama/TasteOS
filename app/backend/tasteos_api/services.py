"""Business logic shared by the routes (kept out of the route functions so it is
unit-testable and reusable by the export/seed scripts)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import FeedbackEvent, PantryItem, Profile, User
from .schemas import PantryMatch, UserOut
from .vocab import STAPLES


def get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"user {user_id} not found")
    return user


def ensure_profile(db: Session, user: User) -> Profile:
    if user.profile is None:
        user.profile = Profile(
            user_id=user.id,
            diets=[],
            allergies=[],
            cuisines=[],
            liked_ingredients=[],
            disliked_ingredients=[],
            onboarded=False,
        )
        db.flush()
    return user.profile


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        is_demo=user.is_demo,
        persona_blurb=user.persona_blurb,
        onboarded=bool(user.profile and user.profile.onboarded),
        created_at=user.created_at,
    )


def unique_username(db: Session, email: str) -> str:
    """Derive a public handle from the e-mail local part (vera.k@x.com -> vera_k, vera_k2, ...)."""
    import re

    base = re.sub(r"[^a-z0-9_]", "_", email.split("@")[0].lower()).strip("_")[:24] or "cook"
    if len(base) < 3:
        base = f"{base}_cook"
    candidate, n = base, 1
    while db.scalars(select(User.id).where(User.username == candidate)).first() is not None:
        n += 1
        candidate = f"{base}{n}"
    return candidate


def saved_recipe_ids(db: Session, user_id: int) -> list[int]:
    """Current saved set = replay of save/unsave events, most recently saved first."""
    rows = db.execute(
        select(FeedbackEvent.recipe_id, FeedbackEvent.event_type)
        .where(FeedbackEvent.user_id == user_id, FeedbackEvent.event_type.in_(["save", "unsave"]))
        .order_by(FeedbackEvent.created_at, FeedbackEvent.id)
    ).all()
    state: dict[int, bool] = {}
    for recipe_id, etype in rows:
        state.pop(recipe_id, None)  # re-insert so order reflects the latest action
        state[recipe_id] = etype == "save"
    return [rid for rid, saved in reversed(state.items()) if saved]


def pantry_of(user: User) -> list[str]:
    return [p.ingredient for p in user.pantry_items]


def set_pantry(db: Session, user: User, items: list[str]) -> list[str]:
    current = {p.ingredient: p for p in user.pantry_items}
    wanted = list(dict.fromkeys(items))
    for name, item in current.items():
        if name not in wanted:
            user.pantry_items.remove(item)
    for name in wanted:
        if name not in current:
            user.pantry_items.append(PantryItem(ingredient=name))
    db.flush()
    return sorted(wanted)


def build_user_profile(db: Session, user: User) -> dict[str, Any]:
    """The dict passed to recommend() - see adapters/recommender.py."""
    p = user.profile
    events = db.execute(
        select(FeedbackEvent.recipe_id, FeedbackEvent.event_type, FeedbackEvent.rating)
        .where(FeedbackEvent.user_id == user.id)
        .order_by(FeedbackEvent.created_at)
    ).all()
    ratings: dict[str, int] = {}
    cooked: list[int] = []
    skipped: list[int] = []
    for recipe_id, event_type, rating in events:
        if event_type == "rating" and rating is not None:
            ratings[str(recipe_id)] = rating  # latest wins
        elif event_type == "cooked" and recipe_id not in cooked:
            cooked.append(recipe_id)
        elif event_type == "skip" and recipe_id not in skipped:
            skipped.append(recipe_id)
    return {
        "user_id": user.id,
        "diets": list(p.diets) if p else [],
        "allergies": list(p.allergies) if p else [],
        "cuisines": list(p.cuisines) if p else [],
        "liked_ingredients": list(p.liked_ingredients) if p else [],
        "disliked_ingredients": list(p.disliked_ingredients) if p else [],
        "ratings": ratings,
        "cooked": cooked,
        "skipped": skipped,
    }


def violates_profile(recipe: dict[str, Any], profile: dict[str, Any]) -> str | None:
    """Hard safety filter applied to every recommendation, whatever the model says."""
    for d in profile["diets"]:
        if d not in recipe["diet_tags"]:
            return f"not {d}"
    for a in profile["allergies"]:
        if a in recipe["allergens"]:
            return f"contains {a}"
    disliked = set(profile["disliked_ingredients"])
    if disliked & set(recipe["ingredients"]):
        return "contains a disliked ingredient"
    return None


def pantry_match(recipe: dict[str, Any], pantry: list[str]) -> PantryMatch:
    have = set(pantry)
    needed = [i for i in recipe["ingredients"] if i not in STAPLES]
    matched = [i for i in needed if i in have]
    missing = [i for i in needed if i not in have]
    return PantryMatch(
        matched=matched, missing=missing, ratio=round(len(matched) / max(len(needed), 1), 3)
    )


def explain(
    recipe: dict[str, Any], profile: dict[str, Any], match: PantryMatch, model_reasons: list[str]
) -> list[str]:
    reasons: list[str] = []
    if match.matched:
        total = len(match.matched) + len(match.missing)
        reasons.append(f"Matches {len(match.matched)} of {total} ingredients in your pantry")
    if not match.missing:
        reasons.append("You have everything you need")
    if profile["diets"]:
        reasons.append(f"Fits your {', '.join(profile['diets'])} diet")
    if recipe.get("cuisine") and recipe["cuisine"] in profile["cuisines"]:
        reasons.append(f"You like {recipe['cuisine'].replace('-', ' ').title()} food")
    for r in model_reasons:
        if r and r not in reasons:
            reasons.append(r)
    return reasons
