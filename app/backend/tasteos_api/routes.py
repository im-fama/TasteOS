"""All HTTP endpoints. Grouped by tag so the OpenAPI docs read well."""

from __future__ import annotations

import io
import logging
import time
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import __version__, metrics
from .catalog import Catalog
from .db import FeedbackEvent, RecommendationLog, User
from .export import export_feedback_rows, write_csv
from .schemas import (
    AuthOut,
    ComponentStatus,
    DemoLoginIn,
    FeedbackIn,
    FeedbackOut,
    Health,
    IngredientSuggestions,
    LoginIn,
    Meta,
    ModifyRequest,
    ModifyResponse,
    Pantry,
    ProfileIn,
    ProfileOut,
    Recipe,
    RecipePage,
    RecipeSummary,
    RecommendationItem,
    RecommendRequest,
    RecommendResponse,
    SignupIn,
    UserOut,
)
from .security import hash_password, make_token, read_token, verify_password
from .services import (
    build_user_profile,
    ensure_profile,
    explain,
    pantry_match,
    pantry_of,
    saved_recipe_ids,
    set_pantry,
    unique_username,
    user_out,
    violates_profile,
)
from .vocab import ALLERGENS, CUISINES, DIETS, EVENT_TYPES

log = logging.getLogger("tasteos.api")
router = APIRouter()


# ------------------------------------------------------------------ deps


def get_db(request: Request):
    db: Session = request.app.state.SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_catalog(request: Request) -> Catalog:
    return request.app.state.catalog


def request_id(request: Request) -> str:
    return request.state.request_id


def current_user(
    request: Request,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
) -> User:
    """Resolve 'Authorization: Bearer <token>' to a user, else 401."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401, detail="Not signed in", headers={"WWW-Authenticate": "Bearer"}
        )
    user_id = read_token(authorization[7:].strip(), request.app.state.settings.secret_key)
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Session expired, please sign in again",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def owned_user(user_id: int, me: User = Depends(current_user)) -> User:
    """Path user must be the signed-in user."""
    if me.id != user_id:
        raise HTTPException(status_code=403, detail="You can only access your own account")
    return me


def _require_self(me: User, user_id: int | None) -> None:
    if user_id is not None and user_id != me.id:
        raise HTTPException(status_code=403, detail="user_id does not match the signed-in user")


def _auth_out(request: Request, user: User) -> AuthOut:
    st = request.app.state.settings
    ttl = st.token_ttl_hours * 3600
    return AuthOut(
        token=make_token(user.id, st.secret_key, ttl), expires_in=ttl, user=user_out(user)
    )


# ------------------------------------------------------------------ system


@router.get("/health", response_model=Health, tags=["system"])
def health(request: Request, db: Session = Depends(get_db)) -> Health:
    st = request.app.state
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    rec = ComponentStatus(
        backend=st.settings.recommender_backend,
        version=st.recommender.version,
        healthy=st.recommender_error is None,
        error=st.recommender_error,
    )
    mod = ComponentStatus(
        backend=st.settings.modifier_backend,
        version=st.modifier.version,
        healthy=st.modifier_error is None,
        error=st.modifier_error,
    )
    ok = db_ok and rec.healthy and mod.healthy and len(st.catalog) > 0
    return Health(
        status="ok" if ok else "degraded",
        app_version=__version__,
        database=db_ok,
        catalog_recipes=len(st.catalog),
        catalog_source=st.catalog.source,
        recommender=rec,
        modifier=mod,
    )


@router.get("/metrics", tags=["system"], response_class=PlainTextResponse)
def prometheus_metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/meta", response_model=Meta, tags=["system"])
def meta(catalog: Catalog = Depends(get_catalog)) -> Meta:
    return Meta(
        diets=list(DIETS),
        allergens=list(ALLERGENS),
        cuisines=list(CUISINES),
        courses=catalog.courses,
        event_types=list(EVENT_TYPES),
    )


# ------------------------------------------------------------------ users


@router.post(
    "/auth/signup", response_model=AuthOut, status_code=status.HTTP_201_CREATED, tags=["auth"]
)
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)) -> AuthOut:
    if db.scalars(select(User.id).where(User.email == body.email)).first() is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(
        username=unique_username(db, body.email),
        display_name=body.display_name,
        email=body.email,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists"
        ) from exc
    ensure_profile(db, user)
    log.info("signup", extra={"user_id": user.id})
    return _auth_out(request, user)


@router.post("/auth/login", response_model=AuthOut, tags=["auth"])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> AuthOut:
    user = db.scalars(select(User).where(User.email == body.email.strip().lower())).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return _auth_out(request, user)


@router.post("/auth/demo", response_model=AuthOut, tags=["auth"])
def demo_login(body: DemoLoginIn, request: Request, db: Session = Depends(get_db)) -> AuthOut:
    """Passwordless sign-in, only for the seeded demo personas."""
    user = db.scalars(
        select(User).where(User.username == body.username, User.is_demo.is_(True))
    ).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Unknown demo persona")
    return _auth_out(request, user)


@router.get("/auth/me", response_model=UserOut, tags=["auth"])
def me(user: User = Depends(current_user)) -> UserOut:
    return user_out(user)


@router.get("/auth/personas", response_model=list[UserOut], tags=["auth"])
def personas(db: Session = Depends(get_db)) -> list[UserOut]:
    return [
        user_out(u)
        for u in db.scalars(select(User).where(User.is_demo.is_(True)).order_by(User.id)).unique()
    ]


@router.get("/users/{user_id}", response_model=UserOut, tags=["users"])
def get_user(user: User = Depends(owned_user)) -> UserOut:
    return user_out(user)


@router.get("/users/{user_id}/profile", response_model=ProfileOut, tags=["users"])
def get_profile(user: User = Depends(owned_user), db: Session = Depends(get_db)) -> ProfileOut:
    return ProfileOut.model_validate(ensure_profile(db, user))


@router.put("/users/{user_id}/profile", response_model=ProfileOut, tags=["users"])
def put_profile(
    body: ProfileIn, user: User = Depends(owned_user), db: Session = Depends(get_db)
) -> ProfileOut:
    p = ensure_profile(db, user)
    for field, value in body.model_dump().items():
        setattr(p, field, value)
    p.onboarded = True
    db.flush()
    return ProfileOut.model_validate(p)


@router.get("/users/{user_id}/pantry", response_model=Pantry, tags=["users"])
def get_pantry(user: User = Depends(owned_user)) -> Pantry:
    return Pantry(items=pantry_of(user))


@router.put("/users/{user_id}/pantry", response_model=Pantry, tags=["users"])
def put_pantry(
    body: Pantry, user: User = Depends(owned_user), db: Session = Depends(get_db)
) -> Pantry:
    return Pantry(items=set_pantry(db, user, body.items))


@router.get("/users/{user_id}/saved", response_model=list[RecipeSummary], tags=["users"])
def saved(
    user: User = Depends(owned_user),
    db: Session = Depends(get_db),
    catalog: Catalog = Depends(get_catalog),
) -> list[RecipeSummary]:
    out = []
    for rid in saved_recipe_ids(db, user.id):
        r = catalog.get(rid)
        if r is not None:
            out.append(RecipeSummary.model_validate(r))
    return out


@router.get("/users/{user_id}/feedback", response_model=list[FeedbackOut], tags=["feedback"])
def user_feedback(
    limit: int = Query(50, ge=1, le=500),
    user: User = Depends(owned_user),
    db: Session = Depends(get_db),
):
    user_id = user.id
    rows = db.scalars(
        select(FeedbackEvent)
        .where(FeedbackEvent.user_id == user_id)
        .order_by(FeedbackEvent.created_at.desc(), FeedbackEvent.id.desc())
        .limit(limit)
    ).all()
    return [FeedbackOut.model_validate(r) for r in rows]


# ------------------------------------------------------------------ recipes


@router.get("/recipes", response_model=RecipePage, tags=["recipes"])
def list_recipes(
    q: str | None = None,
    diet: list[str] = Query(default=[]),
    cuisine: str | None = None,
    course: str | None = None,
    exclude_allergen: list[str] = Query(
        default=[], description="Hide recipes with these allergens"
    ),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    catalog: Catalog = Depends(get_catalog),
) -> RecipePage:
    total, hits = catalog.search(
        q=q,
        diets=diet,
        cuisine=cuisine,
        course=course,
        exclude_allergens=exclude_allergen,
        limit=limit,
        offset=offset,
    )
    return RecipePage(total=total, items=[RecipeSummary.model_validate(h) for h in hits])


@router.get("/recipes/{recipe_id}", response_model=Recipe, tags=["recipes"])
def get_recipe(recipe_id: int, catalog: Catalog = Depends(get_catalog)) -> Recipe:
    r = catalog.get(recipe_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"recipe {recipe_id} not found")
    return Recipe.model_validate(r)


@router.get("/ingredients", response_model=IngredientSuggestions, tags=["recipes"])
def ingredients(
    q: str = "", limit: int = Query(15, ge=1, le=100), catalog: Catalog = Depends(get_catalog)
) -> IngredientSuggestions:
    return IngredientSuggestions(items=catalog.suggest_ingredients(q, limit))


# ------------------------------------------------------------------ recommend


@router.post("/recommend", response_model=RecommendResponse, tags=["recommend"])
def recommend(
    body: RecommendRequest,
    request: Request,
    db: Session = Depends(get_db),
    catalog: Catalog = Depends(get_catalog),
    me: User = Depends(current_user),
) -> RecommendResponse:
    _require_self(me, body.user_id)
    st = request.app.state
    rid = request_id(request)
    user = me
    ensure_profile(db, user)
    profile = build_user_profile(db, user)
    pantry = (
        [p.strip().lower() for p in body.pantry] if body.pantry is not None else pantry_of(user)
    )

    fallback = False
    ask = min(body.k * 3 + len(body.exclude_recipe_ids), 200)  # headroom for the safety filter
    try:
        raw = st.recommender.recommend(profile, pantry, ask)
        version = st.recommender.version
    except Exception:  # noqa: BLE001 - never fail the feed because of the model
        log.exception("recommender failed; serving mock", extra={"request_id": rid})
        raw = st.fallback_recommender.recommend(profile, pantry, ask)
        version = st.fallback_recommender.version + "+fallback"
        fallback = True

    excluded = set(body.exclude_recipe_ids)
    items: list[RecommendationItem] = []
    for row in raw:
        recipe = catalog.get(int(row["recipe_id"]))
        if recipe is None or recipe["recipe_id"] in excluded:
            continue
        if violates_profile(recipe, profile):
            metrics.RECOMMEND_SAFETY_FILTERED.inc()
            continue
        match = pantry_match(recipe, pantry)
        items.append(
            RecommendationItem(
                recipe=RecipeSummary.model_validate(recipe),
                score=float(row.get("score", 0.0)),
                reasons=explain(recipe, profile, match, list(row.get("reasons") or [])),
                pantry_match=match,
            )
        )
        if len(items) >= body.k:
            break

    db.add(
        RecommendationLog(
            request_id=rid,
            user_id=user.id,
            model_version=version,
            recipe_ids=[i.recipe.recipe_id for i in items],
            scores=[i.score for i in items],
        )
    )
    metrics.RECOMMEND_REQUESTS.labels(version, str(fallback).lower()).inc()
    metrics.RECOMMEND_IMPRESSIONS.inc(len(items))
    for i in items:
        metrics.MODEL_SCORE.observe(min(max(i.score, 0.0), 1.0))
    return RecommendResponse(request_id=rid, model_version=version, user_id=user.id, items=items)


# ------------------------------------------------------------------ modify


@router.post("/modify", response_model=ModifyResponse, tags=["modify"])
def modify(
    body: ModifyRequest,
    request: Request,
    db: Session = Depends(get_db),
    catalog: Catalog = Depends(get_catalog),
    me: User = Depends(current_user),
) -> ModifyResponse:
    _require_self(me, body.user_id)
    st = request.app.state
    rid = request_id(request)
    recipe = catalog.get(body.recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=f"recipe {body.recipe_id} not found")

    constraints = body.constraints.model_dump()
    t0 = time.perf_counter()
    fallback_reason = "llm_unavailable"
    try:
        out = st.modifier.modify(body.recipe_id, constraints, recipe)
        version = out.get("version") or st.modifier.version
    except Exception:  # noqa: BLE001
        log.exception("modifier failed; serving rules-only mock", extra={"request_id": rid})
        out = st.fallback_modifier.modify(body.recipe_id, constraints, recipe)
        out["notice"] = "The AI rewriter is unavailable, so this is a rules-only version."
        out["fallback_used"] = True
        version = st.fallback_modifier.version + "+fallback"
        fallback_reason = "error"
    elapsed = time.perf_counter() - t0

    resp = ModifyResponse(
        request_id=rid,
        recipe_id=body.recipe_id,
        modifier_version=version,
        original=Recipe.model_validate(recipe),
        modified=out["modified"],
        diff=out.get("diff", []),
        guardrail=out["guardrail"],
        usage=out.get("usage") or {"model": "unknown", "latency_ms": elapsed * 1000},
        fallback_used=bool(out.get("fallback_used", False)),
        notice=out.get("notice"),
    )
    metrics.MODIFY_REQUESTS.labels(
        version, str(resp.guardrail.passed).lower(), str(resp.fallback_used).lower()
    ).inc()
    metrics.MODIFY_LATENCY.observe(elapsed)
    if getattr(st, "app_emits_llm_metrics", False) and metrics.LLM.tokens is not None:
        metrics.LLM.tokens.labels("prompt").inc(resp.usage.prompt_tokens)
        metrics.LLM.tokens.labels("completion").inc(resp.usage.completion_tokens)
        metrics.LLM.cost.inc(resp.usage.cost_usd)
        if resp.fallback_used:
            metrics.LLM.fallback.labels(fallback_reason).inc()
    log.info(
        "modify",
        extra={
            "request_id": rid,
            "recipe_id": body.recipe_id,
            "modifier": version,
            "guardrail_passed": resp.guardrail.passed,
            "cost_usd": resp.usage.cost_usd,
        },
    )
    return resp


# ------------------------------------------------------------------ feedback


@router.post(
    "/feedback", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED, tags=["feedback"]
)
def feedback(
    body: FeedbackIn,
    request: Request,
    db: Session = Depends(get_db),
    catalog: Catalog = Depends(get_catalog),
    me: User = Depends(current_user),
) -> FeedbackOut:
    _require_self(me, body.user_id)
    if body.recipe_id not in catalog:
        raise HTTPException(status_code=404, detail=f"recipe {body.recipe_id} not found")
    model_version = body.model_version
    if model_version is None and body.request_id:
        model_version = db.scalar(
            select(RecommendationLog.model_version).where(
                RecommendationLog.request_id == body.request_id
            )
        )
    ev = FeedbackEvent(**body.model_dump(exclude={"model_version"}), model_version=model_version)
    db.add(ev)
    db.flush()
    metrics.FEEDBACK.labels(body.event_type).inc()
    if body.rating is not None:
        metrics.RATING.observe(body.rating)
    log.info(
        "feedback",
        extra={
            "request_id": request_id(request),
            "event_type": body.event_type,
            "recipe_id": body.recipe_id,
            "user_id": body.user_id,
        },
    )
    return FeedbackOut.model_validate(ev)


@router.get(
    "/feedback/export",
    tags=["feedback"],
    response_class=PlainTextResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
def feedback_export(
    request: Request,
    since: datetime | None = None,
    db: Session = Depends(get_db),
    x_admin_token: str | None = Header(default=None),
) -> Response:
    """Feedback events in A's ingestion format (CSV). Used by the retrain loop.
    If ADMIN_TOKEN is configured, the X-Admin-Token header must match it."""
    expected = request.app.state.settings.admin_token
    if expected and x_admin_token != expected:
        raise HTTPException(status_code=401, detail="X-Admin-Token required")
    rows = export_feedback_rows(
        db, since=since, user_id_offset=request.app.state.settings.app_user_id_offset
    )
    buf = io.StringIO()
    write_csv(rows, buf)
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=feedback_export.csv"},
    )


@router.get("/feedback/stats", tags=["feedback"])
def feedback_stats(db: Session = Depends(get_db)) -> dict[str, int]:
    rows = db.execute(
        select(FeedbackEvent.event_type, func.count()).group_by(FeedbackEvent.event_type)
    ).all()
    return {etype: n for etype, n in rows}
