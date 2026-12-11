"""Gemini-backed recipe modifier with C-owned rules first and A's tagger guardrails."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from tasteos_api.adapters.tagger import (
    DIETS as TAGGER_DIETS,
)
from tasteos_api.adapters.tagger import (
    find_violations,
    tag_ingredient,
    tag_recipe,
)

from .budget import can_call_llm, register_cost
from .substitutions import VERSION as SUBSTITUTION_VERSION
from .substitutions import find_swap

VERSION = f"gemini-prompt-v1+{SUBSTITUTION_VERSION}"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_ATTEMPTS = 2
_GEMINI_REQUEST_LOCK = threading.Lock()
_NEXT_GEMINI_REQUEST_AT = 0.0
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "modifier-v1.txt"
PROMPT_TEXT = PROMPT_PATH.read_text(encoding="utf-8")
PROMPT_VERSION = "modifier-v1"
PROMPT_HASH = hashlib.sha256(PROMPT_TEXT.encode("utf-8")).hexdigest()

_DIET_TAGGER_NAMES = {
    "vegan": "vegan",
    "vegetarian": "vegetarian",
    "pescatarian": "pescatarian",
    "gluten-free": "gluten_free",
    "dairy-free": "dairy_free",
    "egg-free": "egg_free",
    "nut-free": "nut_free",
    "halal": "halal",
}
DIET_CATEGORIES = {
    diet: TAGGER_DIETS[tagger_diet] for diet, tagger_diet in _DIET_TAGGER_NAMES.items()
}

ALLERGEN_CATEGORIES = {
    "gluten": {"gluten"},
    "dairy": {"dairy"},
    "egg": {"egg"},
    "peanut": {"nuts"},
    "tree-nut": {"nuts"},
    "soy": {"soy"},
    "fish": {"fish"},
    "shellfish": {"shellfish"},
    "sesame": {"sesame"},
}


def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", str(value).lower().strip())


def _replace_word(text: str, old: str, new: str) -> str:
    return re.sub(rf"\b{re.escape(old)}(s|es)?\b", new, text, flags=re.IGNORECASE)


def _prompt(
    recipe_id: int,
    constraints: dict[str, Any],
    recipe: dict[str, Any],
    rules_baseline: dict[str, Any],
) -> str:
    return PROMPT_TEXT.format(
        recipe_id=recipe_id,
        constraints_json=json.dumps(constraints, ensure_ascii=False),
        recipe_json=json.dumps(recipe, ensure_ascii=False),
        baseline_json=json.dumps(rules_baseline, ensure_ascii=False),
    )


def _pace_gemini_request() -> None:
    global _NEXT_GEMINI_REQUEST_AT
    interval = float(os.getenv("GEMINI_MIN_REQUEST_INTERVAL_SECONDS", "0"))
    if interval < 0:
        raise ValueError("GEMINI_MIN_REQUEST_INTERVAL_SECONDS must be non-negative")
    if interval == 0:
        return
    with _GEMINI_REQUEST_LOCK:
        now = time.monotonic()
        delay = max(0.0, _NEXT_GEMINI_REQUEST_AT - now)
        if delay:
            time.sleep(delay)
        _NEXT_GEMINI_REQUEST_AT = max(now, _NEXT_GEMINI_REQUEST_AT) + interval


def _call_gemini(prompt: str) -> tuple[dict[str, Any], str, int, int]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip()
    timeout = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    _pace_gemini_request()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))

    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no candidates")
    parts = candidates[0].get("content", {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts).strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()

    usage = data.get("usageMetadata") or {}
    return (
        json.loads(text),
        model,
        int(usage.get("promptTokenCount", 0)),
        int(usage.get("candidatesTokenCount", 0)),
    )


def _forbidden_categories(constraints: dict[str, Any]) -> set[str]:
    forbidden: set[str] = set()
    for diet in constraints.get("diets") or []:
        forbidden |= DIET_CATEGORIES.get(_normalise(diet), set())
    for allergen in constraints.get("allergies") or []:
        forbidden |= ALLERGEN_CATEGORIES.get(_normalise(allergen), set())
    return forbidden


def _diet_tags(ingredients: list[str]) -> list[str]:
    flags = tag_recipe(ingredients)
    tags: list[str] = []
    if flags["is_vegan"]:
        tags.append("vegan")
    if flags["is_vegetarian"]:
        tags.append("vegetarian")
    if flags["is_pescatarian"]:
        tags.append("pescatarian")
    if flags["is_gluten_free"]:
        tags.append("gluten-free")
    if flags["is_dairy_free"]:
        tags.append("dairy-free")
    if flags["is_egg_free"]:
        tags.append("egg-free")
    if flags["is_nut_free"]:
        tags.append("nut-free")
    if flags["is_halal"]:
        tags.append("halal")
    return tags


def _allergens(ingredients: list[str]) -> list[str]:
    allergens: list[str] = []
    for ingredient in ingredients:
        cats = tag_ingredient(ingredient)
        if "gluten" in cats:
            allergens.append("gluten")
        if "dairy" in cats:
            allergens.append("dairy")
        if "egg" in cats:
            allergens.append("egg")
        if "nuts" in cats:
            allergens.append("peanut" if "peanut" in ingredient else "tree-nut")
        if "soy" in cats:
            allergens.append("soy")
        if "fish" in cats:
            allergens.append("fish")
        if "shellfish" in cats:
            allergens.append("shellfish")
        if "sesame" in cats:
            allergens.append("sesame")
    return list(dict.fromkeys(allergens))


def _rules_first(recipe: dict[str, Any], constraints: dict[str, Any]) -> dict[str, Any]:
    """Apply D's rules-first substitution algorithm with C's versioned knowledge base."""
    forbidden = _forbidden_categories(constraints)
    excluded = {
        _normalise(v) for v in constraints.get("exclude_ingredients") or [] if str(v).strip()
    }
    missing = {
        _normalise(v) for v in constraints.get("missing_ingredients") or [] if str(v).strip()
    }
    avoid = excluded | missing

    ingredients: list[str] = []
    ingredients_raw: list[str] = []
    steps = list(recipe["steps"])
    diff: list[dict[str, Any]] = []
    step_changes = 0

    raws = recipe["ingredients_raw"]
    for index, name_value in enumerate(recipe["ingredients"]):
        name = _normalise(name_value)
        raw = raws[index] if index < len(raws) else name
        bad = tag_ingredient(name) & forbidden
        if bad:
            reason = f"contains {', '.join(sorted(bad))}"
        elif name in excluded:
            reason = "you asked to leave it out"
        elif name in missing:
            reason = "you don't have it"
        else:
            ingredients.append(name)
            ingredients_raw.append(raw)
            continue

        swap = find_swap(
            name,
            forbidden,
            avoid=avoid,
            category_tagger=tag_ingredient,
        )
        if swap:
            ingredients.append(swap)
            ingredients_raw.append(
                _replace_word(raw, name, swap) if name in raw.lower() else f"{raw} -> {swap}"
            )
            diff.append(
                {"action": "replace", "original": name, "replacement": swap, "reason": reason}
            )
            for step_index, step in enumerate(steps):
                updated = _replace_word(step, name, swap)
                if updated == step and len(name.split()) > 1:
                    updated = _replace_word(step, name.split()[0], swap)
                if updated != step:
                    steps[step_index] = updated
                    step_changes += 1
        else:
            diff.append(
                {"action": "remove", "original": name, "replacement": None, "reason": reason}
            )

    if step_changes:
        diff.append(
            {
                "action": "step_change",
                "original": None,
                "replacement": None,
                "reason": f"{step_changes} step(s) rewritten to use the substitutions",
            }
        )

    diets = [_normalise(d) for d in constraints.get("diets") or []]
    allergies = [_normalise(a) for a in constraints.get("allergies") or []]
    label = ", ".join(diets + [f"{allergen}-free" for allergen in allergies])
    name = f"{recipe['name']} ({label})" if label else recipe["name"]
    return {
        "name": name,
        "ingredients": ingredients,
        "ingredients_raw": ingredients_raw,
        "steps": steps,
        "diet_tags": _diet_tags(ingredients),
        "allergens": _allergens(ingredients),
        "_diff": diff,
    }


def _guardrail(
    original: dict[str, Any],
    modified: dict[str, Any],
    constraints: dict[str, Any],
) -> dict[str, Any]:
    ingredients_value = modified.get("ingredients")
    if not isinstance(ingredients_value, list) or not ingredients_value:
        return {
            "passed": False,
            "violations": ["modified ingredients are missing"],
            "checked_by": "a-tagger-v1",
        }

    ingredients = [_normalise(value) for value in ingredients_value if str(value).strip()]
    violations: list[str] = []

    diets = [_normalise(value) for value in constraints.get("diets") or []]
    allergies = [_normalise(value) for value in constraints.get("allergies") or []]
    excluded = {
        _normalise(value)
        for value in constraints.get("exclude_ingredients") or []
        if str(value).strip()
    }
    missing = {
        _normalise(value)
        for value in constraints.get("missing_ingredients") or []
        if str(value).strip()
    }

    for diet in diets:
        tagger_diet = _DIET_TAGGER_NAMES.get(diet)
        if tagger_diet in TAGGER_DIETS:
            violations.extend(
                f"{ingredient}: contains forbidden category {category}"
                for ingredient, category in find_violations(ingredients, tagger_diet)
            )

    all_categories: set[str] = set()
    for ingredient in ingredients:
        all_categories |= tag_ingredient(ingredient)
    for allergen in allergies:
        if all_categories & ALLERGEN_CATEGORIES.get(allergen, set()):
            violations.append(f"contains {allergen}")

    ingredient_set = set(ingredients)
    violations.extend(
        f"{ingredient}: is explicitly excluded" for ingredient in sorted(excluded & ingredient_set)
    )
    violations.extend(
        f"{ingredient}: is listed as missing" for ingredient in sorted(missing & ingredient_set)
    )

    steps = modified.get("steps")
    if not isinstance(steps, list) or not all(
        isinstance(step, str) and step.strip() for step in steps
    ):
        violations.append("modified steps are missing or invalid")

    modified["ingredients"] = ingredients
    modified["ingredients_raw"] = (
        [str(value).strip() for value in modified["ingredients_raw"] if str(value).strip()]
        if isinstance(modified.get("ingredients_raw"), list)
        else list(ingredients)
    )
    modified["steps"] = [str(step).strip() for step in steps] if isinstance(steps, list) else []
    modified["name"] = str(modified.get("name") or original["name"]).strip()
    modified["diet_tags"] = _diet_tags(ingredients)
    modified["allergens"] = _allergens(ingredients)
    return {
        "passed": not violations,
        "violations": list(dict.fromkeys(violations)),
        "checked_by": "a-tagger-v1",
    }


def _diff(
    original: dict[str, Any], modified: dict[str, Any], returned: Any
) -> list[dict[str, Any]]:
    if isinstance(returned, list):
        clean = []
        for item in returned:
            if not isinstance(item, dict):
                continue
            if item.get("action") not in {"replace", "remove", "add", "step_change"}:
                continue
            clean.append(
                {
                    "action": item["action"],
                    "original": item.get("original"),
                    "replacement": item.get("replacement"),
                    "reason": str(item.get("reason") or ""),
                }
            )
        if clean:
            return clean

    original_set = set(original["ingredients"])
    modified_set = set(modified["ingredients"])
    return [
        *[
            {
                "action": "remove",
                "original": item,
                "replacement": None,
                "reason": "removed by requested modification",
            }
            for item in sorted(original_set - modified_set)
        ],
        *[
            {
                "action": "add",
                "original": None,
                "replacement": item,
                "reason": "added as a substitution",
            }
            for item in sorted(modified_set - original_set)
        ],
    ]


def _cost(prompt_tokens: int, completion_tokens: int) -> float:
    input_cost = float(os.getenv("GEMINI_INPUT_COST_USD_PER_M", "0.10")) / 1_000_000
    output_cost = float(os.getenv("GEMINI_OUTPUT_COST_USD_PER_M", "0.40")) / 1_000_000
    return round(prompt_tokens * input_cost + completion_tokens * output_cost, 8)


def _rules_fallback(
    recipe: dict[str, Any],
    rules_baseline: dict[str, Any],
    constraints: dict[str, Any],
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    started: float,
    notice: str,
    retry_count: int = 0,
    refusal_reason: str = "llm_unavailable",
    budget_status: str = "ok",
) -> dict[str, Any]:
    modified = {key: value for key, value in rules_baseline.items() if not key.startswith("_")}
    guardrail = _guardrail(recipe, modified, constraints)
    elapsed = (time.perf_counter() - started) * 1000
    return {
        "modified": modified,
        "diff": rules_baseline["_diff"],
        "guardrail": guardrail,
        "fallback_used": True,
        "notice": notice,
        "version": VERSION,
        "usage": {
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cost_usd": _cost(prompt_tokens, completion_tokens),
            "latency_ms": round(elapsed, 2),
            "retry_count": retry_count,
            "refusal": True,
            "refusal_reason": refusal_reason,
            "budget_status": budget_status,
            "prompt_version": PROMPT_VERSION,
            "prompt_hash": PROMPT_HASH,
        },
    }


def modify(recipe_id: int, constraints: dict[str, Any], recipe: dict[str, Any]) -> dict[str, Any]:
    """Rules-first Gemini modification with one guardrail retry."""
    started = time.perf_counter()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    prompt_tokens = 0
    completion_tokens = 0
    rules_baseline = _rules_first(recipe, constraints)
    violations: list[str] = []
    budget_allowed, budget_reason = can_call_llm()
    if not budget_allowed:
        return _rules_fallback(
            recipe,
            rules_baseline,
            constraints,
            model,
            prompt_tokens,
            completion_tokens,
            started,
            "The Gemini daily budget is exhausted, so this rules-only version is used.",
            refusal_reason="daily_budget_shutdown",
            budget_status=budget_reason or "daily_budget_shutdown",
        )

    for attempt in range(MAX_ATTEMPTS):
        prompt = _prompt(recipe_id, constraints, recipe, rules_baseline)
        if violations:
            prompt += "\nPrevious output failed validation. Violations:\n" + "\n".join(
                f"- {violation}" for violation in violations
            )
        try:
            response, model, call_prompt_tokens, call_completion_tokens = _call_gemini(prompt)
        except Exception as exc:
            return _rules_fallback(
                recipe,
                rules_baseline,
                constraints,
                model,
                prompt_tokens,
                completion_tokens,
                started,
                f"The AI rewriter is unavailable, so this rules-only version is used. ({type(exc).__name__})",
                retry_count=attempt,
                refusal_reason="llm_unavailable",
                budget_status="ok",
            )
        prompt_tokens += call_prompt_tokens
        completion_tokens += call_completion_tokens
        call_cost = _cost(call_prompt_tokens, call_completion_tokens)
        budget = register_cost(call_cost)
        if budget["request_over_ceiling"]:
            return _rules_fallback(
                recipe,
                rules_baseline,
                constraints,
                model,
                prompt_tokens,
                completion_tokens,
                started,
                "The Gemini call exceeded the per-request cost ceiling, so this rules-only version is used.",
                retry_count=attempt,
                refusal_reason="request_cost_ceiling",
                budget_status="request_cost_ceiling",
            )
        if budget["daily_shutdown"]:
            return _rules_fallback(
                recipe,
                rules_baseline,
                constraints,
                model,
                prompt_tokens,
                completion_tokens,
                started,
                "The Gemini daily budget is exhausted, so this rules-only version is used.",
                retry_count=attempt,
                refusal_reason="daily_budget_shutdown",
                budget_status="daily_budget_shutdown",
            )
        if not isinstance(response, dict):
            violations = ["Gemini returned an invalid JSON object"]
            continue

        modified = {
            "name": response.get("name"),
            "ingredients": response.get("ingredients"),
            "ingredients_raw": response.get("ingredients_raw"),
            "steps": response.get("steps"),
        }
        guardrail = _guardrail(recipe, modified, constraints)
        if guardrail["passed"]:
            elapsed = (time.perf_counter() - started) * 1000
            return {
                "modified": modified,
                "diff": _diff(recipe, modified, response.get("diff")),
                "guardrail": guardrail,
                "usage": {
                    "model": model,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "cost_usd": _cost(prompt_tokens, completion_tokens),
                    "latency_ms": round(elapsed, 2),
                    "retry_count": attempt,
                    "refusal": False,
                    "refusal_reason": None,
                    "budget_status": "ok",
                    "prompt_version": PROMPT_VERSION,
                    "prompt_hash": PROMPT_HASH,
                },
                "fallback_used": False,
                "notice": None,
                "version": VERSION,
            }
        violations = guardrail["violations"]

    return _rules_fallback(
        recipe,
        rules_baseline,
        constraints,
        model,
        prompt_tokens,
        completion_tokens,
        started,
        "The AI output did not pass guardrails, so the rules-only substitution result is used.",
        retry_count=1,
        refusal_reason="guardrail_retry_failed",
        budget_status="ok",
    )
