"""Process-local Gemini cost ceiling and daily budget shutdown."""

from __future__ import annotations

import os
import threading
from datetime import UTC, datetime

_lock = threading.Lock()
_day: str | None = None
_spent_usd = 0.0
_daily_shutdown = False


def _float_env(name: str, default: float) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    return max(value, 0.0)


def request_ceiling_usd() -> float:
    return _float_env("GEMINI_REQUEST_COST_CEILING_USD", 0.02)


def daily_budget_usd() -> float:
    return _float_env("GEMINI_DAILY_BUDGET_USD", 5.0)


def reset_for_tests() -> None:
    global _day, _spent_usd, _daily_shutdown
    with _lock:
        _day = None
        _spent_usd = 0.0
        _daily_shutdown = False


def _roll_day() -> None:
    global _day, _spent_usd, _daily_shutdown
    today = datetime.now(UTC).date().isoformat()
    if _day != today:
        _day = today
        _spent_usd = 0.0
        _daily_shutdown = False


def can_call_llm() -> tuple[bool, str | None]:
    global _daily_shutdown
    with _lock:
        _roll_day()
        if _daily_shutdown:
            return False, "daily_budget_shutdown"
        return True, None


def register_cost(cost_usd: float) -> dict[str, object]:
    global _spent_usd, _daily_shutdown
    with _lock:
        _roll_day()
        cost = max(float(cost_usd), 0.0)
        _spent_usd += cost
        request_limit = request_ceiling_usd()
        daily_limit = daily_budget_usd()
        request_over = request_limit > 0 and cost > request_limit
        if daily_limit > 0 and _spent_usd >= daily_limit:
            _daily_shutdown = True
        return {
            "spent_usd": round(_spent_usd, 8),
            "request_over_ceiling": request_over,
            "daily_shutdown": _daily_shutdown,
            "daily_limit_usd": daily_limit,
            "request_limit_usd": request_limit,
        }
