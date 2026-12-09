"""C-owned, versioned substitution knowledge base."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent / "data" / "substitutions-v1.json"


def load_substitutions(path: str | Path = DATA_PATH) -> tuple[str, dict[str, list[str]]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return str(payload["version"]), {str(k): list(v) for k, v in payload["swaps"].items()}


VERSION, SWAPS = load_substitutions()


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", str(text).lower().strip())


def find_swap(
    ingredient: str,
    forbidden_categories: Iterable[str],
    avoid: Iterable[str] = (),
    *,
    swaps: dict[str, list[str]] | None = None,
    category_tagger=None,
) -> str | None:
    """Find the first candidate that is safe and not excluded or missing."""
    forbidden = set(forbidden_categories)
    avoid_set = {normalise(item) for item in avoid}
    name = normalise(ingredient)
    candidates = (swaps or SWAPS).get(name, [])
    if not candidates:
        head = name.split()[0] if name else ""
        candidates = (swaps or SWAPS).get(head, [])
    for candidate in candidates:
        candidate = normalise(candidate)
        if candidate in avoid_set:
            continue
        if category_tagger is not None and set(category_tagger(candidate)) & forbidden:
            continue
        return candidate
    return None
