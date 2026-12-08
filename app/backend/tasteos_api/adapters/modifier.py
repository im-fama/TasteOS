"""Modifier adapter - the seam between the app (D) and C's GenAI service.

CONTRACT (see contracts/README.md):

    modify(recipe_id: int, constraints: dict, recipe: dict) -> dict

    constraints = {
        "diets": [...], "allergies": [...],
        "exclude_ingredients": [...],   # "I don't want X"
        "missing_ingredients": [...],   # "I don't have X" (cook-with-what-I-have)
        "notes": str | None,            # free text, e.g. "make it less spicy"
    }
    recipe = the full catalogue record (so C does not need its own data access)

    returns {
        "modified": {"name", "ingredients", "ingredients_raw", "steps", "diet_tags", "allergens"},
        "diff": [{"action": "replace|remove|add|step_change", "original", "replacement", "reason"}],
        "guardrail": {"passed": bool, "violations": [str], "checked_by": str},
        "usage": {"model": str, "prompt_tokens": int, "completion_tokens": int,
                  "cost_usd": float, "latency_ms": float},
        "fallback_used": bool,      # true when the LLM was skipped (down / over budget)
        "notice": str | None,       # shown to the user
        "version": str,             # prompt / service version, logged with feedback
    }

The Gemini call, prompts, guardrail retries and cost tracking are C's job and
live in genai/. Point MODIFIER_BACKEND=python:genai.service:modify at it.
"""

from __future__ import annotations

import importlib
import logging
import re
import time
from collections.abc import Callable
from typing import Any, Protocol

from .kb import categories_of, find_swap, forbidden_categories, tag_ingredients

log = logging.getLogger(__name__)


class Modifier(Protocol):
    version: str

    def modify(
        self, recipe_id: int, constraints: dict[str, Any], recipe: dict[str, Any]
    ) -> dict[str, Any]: ...


def _replace_word(text: str, old: str, new: str) -> str:
    return re.sub(rf"\b{re.escape(old)}(s|es)?\b", new, text, flags=re.IGNORECASE)


class MockModifier:
    """Rules-only substitution. Mirrors C's planned 'rules-only' baseline."""

    version = "mock-rules-v1"

    def modify(self, recipe_id, constraints, recipe):
        t0 = time.perf_counter()
        diets = list(constraints.get("diets") or [])
        allergies = list(constraints.get("allergies") or [])
        exclude = {e.lower() for e in constraints.get("exclude_ingredients") or []}
        missing = {m.lower() for m in constraints.get("missing_ingredients") or []}
        forbidden = forbidden_categories(diets, allergies)

        new_ingr: list[str] = []
        new_raw: list[str] = []
        steps = list(recipe["steps"])
        diff: list[dict[str, Any]] = []
        step_changes = 0

        raws = recipe["ingredients_raw"]
        for idx, name in enumerate(recipe["ingredients"]):
            raw = raws[idx] if idx < len(raws) else name
            bad = categories_of(name) & forbidden
            if bad:
                reason = f"contains {', '.join(sorted(bad))}"
            elif name in exclude:
                reason = "you asked to leave it out"
            elif name in missing:
                reason = "you don't have it"
            else:
                new_ingr.append(name)
                new_raw.append(raw)
                continue

            swap = find_swap(name, forbidden, avoid=missing | exclude)
            if swap:
                new_ingr.append(swap)
                new_raw.append(
                    _replace_word(raw, name, swap) if name in raw.lower() else f"{raw} -> {swap}"
                )
                diff.append(
                    {"action": "replace", "original": name, "replacement": swap, "reason": reason}
                )
                for i, s in enumerate(steps):
                    updated = _replace_word(s, name, swap)
                    # also catch the head word ("chicken breast" -> "chicken" in steps)
                    head = name.split()[0]
                    if updated == s and len(name.split()) > 1 and categories_of(head):
                        updated = _replace_word(s, head, swap)
                    if updated != s:
                        steps[i] = updated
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
                    "reason": f"{step_changes} step(s) rewritten to use the substitutes",
                }
            )

        diet_tags, allergens = tag_ingredients(new_ingr)
        violations = [f"not {d}" for d in diets if d not in diet_tags]
        violations += [f"contains {a}" for a in allergies if a in allergens]
        violations += [f"still contains {e}" for e in exclude if e in new_ingr]

        label = ", ".join(diets + [f"{a}-free" for a in allergies])
        name = f"{recipe['name']} ({label})" if label else recipe["name"]
        return {
            "modified": {
                "name": name,
                "ingredients": new_ingr,
                "ingredients_raw": new_raw,
                "steps": steps,
                "diet_tags": diet_tags,
                "allergens": allergens,
            },
            "diff": diff,
            "guardrail": {
                "passed": not violations,
                "violations": violations,
                "checked_by": "mock-tagger",
            },
            "usage": {
                "model": "rules-only",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "cost_usd": 0.0,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            },
            "fallback_used": True,
            "notice": "Rule-based substitutions (AI rewrite not connected yet).",
            "version": self.version,
        }


class CallableModifier:
    def __init__(self, fn: Callable[..., dict[str, Any]], version: str):
        self.fn = fn
        self.version = version

    def modify(self, recipe_id, constraints, recipe):
        return self.fn(recipe_id, constraints, recipe=recipe)


def load_modifier(backend: str) -> tuple[Modifier, str | None]:
    try:
        if backend == "mock":
            return MockModifier(), None
        if backend.startswith("python:"):
            spec = backend.removeprefix("python:")
            module, _, attr = spec.partition(":")
            fn = getattr(importlib.import_module(module), attr)
            return CallableModifier(fn, version=spec), None
        raise ValueError(f"Unknown MODIFIER_BACKEND={backend!r}")
    except Exception as exc:  # noqa: BLE001
        log.exception("modifier load failed, falling back to mock")
        return MockModifier(), f"{type(exc).__name__}: {exc}"
