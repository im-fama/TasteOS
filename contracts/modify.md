# modify() contract

Owner: C. Drafted by D so the app could be built against it; the owner confirms or corrects it by PR.

## `modify()` (owner: C) **ASSUMPTION**

```python
def modify(recipe_id: int, constraints: dict, recipe: dict) -> dict:
    ...
# constraints
{"diets": ["vegan"], "allergies": ["gluten"], "exclude_ingredients": [],
 "missing_ingredients": ["parmesan"], "notes": "less spicy"}
# recipe: full catalogue record (see section 4), so genai/ needs no data access of its own
# returns
{
  "modified":  {"name", "ingredients", "ingredients_raw", "steps", "diet_tags", "allergens"},
  "diff":      [{"action": "replace|remove|add|step_change", "original": "butter",
                 "replacement": "olive oil", "reason": "contains dairy"}],
  "guardrail": {"passed": true, "violations": [], "checked_by": "tagger-v1"},
  "usage":     {"model": "gemini-…", "prompt_tokens": 812, "completion_tokens": 640,
                "cost_usd": 0.0004, "latency_ms": 2300},
  "fallback_used": false,
  "notice": null,              # user-facing message, e.g. "AI unavailable, rules-only version"
  "version": "prompt-v3"       # logged with every request + feedback event
}
```

* The **Gemini API key, prompts, retries, guardrail and cost calculation are all inside C's
  package**. The app only forwards the call and displays the result. The key is passed to the API
  container as `GEMINI_API_KEY` so C's package can read it.
* **How to plug in:** set `MODIFIER_BACKEND=python:genai.service:modify`.
* If C's function raises, the app serves the rules-only mock and says so to the user.
* The app exports `tasteos_modify_tokens_total{kind}`, `tasteos_modify_cost_usd_total`,
  `tasteos_modify_latency_seconds` and `tasteos_modify_requests_total{guardrail_passed,fallback_used}`
  from whatever C returns in `usage` and `guardrail`.

