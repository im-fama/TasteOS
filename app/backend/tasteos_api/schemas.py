"""Pydantic request/response models = the REST contract (contracts/openapi.json).

Any change here changes the OpenAPI spec; regenerate it with
``python -m tasteos_api.openapi_export`` and get the consumer to review the PR.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .vocab import Allergen, Diet, EventType

# ---------------------------------------------------------------- users


EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class SignupIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=80, examples=["Vera"])
    email: str = Field(pattern=EMAIL_RE, max_length=254, examples=["vera@example.com"])
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("display_name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("display name cannot be blank")
        return v


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class DemoLoginIn(BaseModel):
    username: str = Field(examples=["vegan_vera"])


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    email: str | None = None
    is_demo: bool
    persona_blurb: str | None = None
    onboarded: bool = False
    created_at: datetime


class AuthOut(BaseModel):
    token: str = Field(description="Send as 'Authorization: Bearer <token>'")
    expires_in: int = Field(description="seconds")
    user: UserOut


def _clean_list(values: list[str]) -> list[str]:
    seen: list[str] = []
    for v in values:
        v = " ".join(v.strip().lower().split())
        if v and v not in seen:
            seen.append(v)
    return seen


class ProfileIn(BaseModel):
    diets: list[Diet] = []
    allergies: list[Allergen] = []
    cuisines: list[str] = []
    liked_ingredients: list[str] = []
    disliked_ingredients: list[str] = []

    @field_validator("cuisines", "liked_ingredients", "disliked_ingredients")
    @classmethod
    def _norm(cls, v: list[str]) -> list[str]:
        return _clean_list(v)

    @field_validator("diets", "allergies")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    onboarded: bool
    updated_at: datetime | None = None


class Pantry(BaseModel):
    items: list[str] = Field(
        default_factory=list, max_length=300, examples=[["chickpeas", "rice", "spinach"]]
    )

    @field_validator("items")
    @classmethod
    def _norm(cls, v: list[str]) -> list[str]:
        return _clean_list(v)


# ---------------------------------------------------------------- recipes


class RecipeSummary(BaseModel):
    recipe_id: int
    name: str
    description: str = ""
    minutes: int | None = None
    cuisine: str | None = None
    course: str | None = Field(None, description="data-v1 course, e.g. main-dish, desserts")
    ingredients: list[str]
    diet_tags: list[str]
    allergens: list[str]
    avg_rating: float | None = None
    n_ratings: int = 0
    image_url: str | None = None
    image_representative: bool = Field(
        False, description="True when image_url is a photo of this kind of dish, not this recipe"
    )


class Recipe(RecipeSummary):
    ingredients_raw: list[str]
    steps: list[str]


class RecipePage(BaseModel):
    total: int
    items: list[RecipeSummary]


class IngredientSuggestions(BaseModel):
    items: list[str]


# ---------------------------------------------------------------- recommend


class RecommendRequest(BaseModel):
    user_id: int
    k: int = Field(10, ge=1, le=50)
    pantry: list[str] | None = Field(None, description="Override the saved pantry for this call")
    exclude_recipe_ids: list[int] = []


class PantryMatch(BaseModel):
    matched: list[str]
    missing: list[str]
    ratio: float = Field(ge=0, le=1)


class RecommendationItem(BaseModel):
    recipe: RecipeSummary
    score: float
    reasons: list[str]
    pantry_match: PantryMatch


class RecommendResponse(BaseModel):
    request_id: str
    model_version: str
    user_id: int
    items: list[RecommendationItem]


# ---------------------------------------------------------------- modify


class ModifyConstraints(BaseModel):
    diets: list[Diet] = []
    allergies: list[Allergen] = []
    exclude_ingredients: list[str] = []
    missing_ingredients: list[str] = []
    notes: str | None = Field(None, max_length=500)

    @field_validator("exclude_ingredients", "missing_ingredients")
    @classmethod
    def _norm(cls, v: list[str]) -> list[str]:
        return _clean_list(v)


class ModifyRequest(BaseModel):
    recipe_id: int
    user_id: int | None = None
    constraints: ModifyConstraints


class DiffEntry(BaseModel):
    action: Literal["replace", "remove", "add", "step_change"]
    original: str | None = None
    replacement: str | None = None
    reason: str = ""


class Guardrail(BaseModel):
    passed: bool
    violations: list[str] = []
    checked_by: str = "unknown"


class Usage(BaseModel):
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0


class ModifiedRecipe(BaseModel):
    name: str
    ingredients: list[str]
    ingredients_raw: list[str]
    steps: list[str]
    diet_tags: list[str] = []
    allergens: list[str] = []


class ModifyResponse(BaseModel):
    request_id: str
    recipe_id: int
    modifier_version: str
    original: Recipe
    modified: ModifiedRecipe
    diff: list[DiffEntry]
    guardrail: Guardrail
    usage: Usage
    fallback_used: bool = False
    notice: str | None = None


# ---------------------------------------------------------------- feedback


class FeedbackIn(BaseModel):
    user_id: int
    recipe_id: int
    event_type: EventType
    rating: int | None = Field(None, ge=1, le=5)
    review: str | None = Field(None, max_length=2000)
    request_id: str | None = Field(None, description="request_id of the /recommend or /modify call")
    model_version: str | None = None
    context: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _rating_rules(self) -> FeedbackIn:
        if self.event_type == "rating" and self.rating is None:
            raise ValueError("rating is required when event_type == 'rating'")
        if self.event_type != "rating" and self.rating is not None:
            raise ValueError("rating is only allowed when event_type == 'rating'")
        return self


class FeedbackOut(FeedbackIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


# ---------------------------------------------------------------- system


class ComponentStatus(BaseModel):
    backend: str
    version: str
    healthy: bool
    error: str | None = None


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    app_version: str
    database: bool
    catalog_recipes: int
    catalog_source: str
    recommender: ComponentStatus
    modifier: ComponentStatus


class Meta(BaseModel):
    diets: list[str]
    allergens: list[str]
    cuisines: list[str]
    courses: list[str] = Field(default_factory=list, description="Courses present in the catalogue")
    event_types: list[str]
