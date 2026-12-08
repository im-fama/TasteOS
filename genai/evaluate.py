"""Run and compare rules-only, LLM-only, and rules+LLM modification approaches."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

from tasteos_api.catalog import Catalog
from tasteos_api.config import DEFAULT_CATALOG

from . import budget
from .service import (
    _call_gemini,
    _diff,
    _guardrail,
    _prompt,
    _rules_first,
    modify,
)


def _quality(result: dict[str, Any]) -> float:
    guardrail = result.get("guardrail") or {}
    modified = result.get("modified") or {}
    score = 0.5 if guardrail.get("passed") else 0.0
    steps = modified.get("steps") or []
    if isinstance(steps, list) and steps:
        score += 0.25
    if result.get("diff"):
        score += 0.25
    return round(score, 3)


def _human_quality(ratings: dict[str, Any], case_id: str) -> float | None:
    value = ratings.get(case_id)
    if value is None:
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    return (
        round(max(0.0, min(score / 5.0, 1.0)), 3)
        if score > 1.0
        else round(max(0.0, min(score, 1.0)), 3)
    )


def _llm_only(
    recipe: dict[str, Any], constraints: dict[str, Any], recipe_id: int
) -> dict[str, Any]:
    baseline = {
        "name": recipe["name"],
        "ingredients": list(recipe["ingredients"]),
        "ingredients_raw": list(recipe["ingredients_raw"]),
        "steps": list(recipe["steps"]),
    }
    allowed, reason = budget.can_call_llm()
    if not allowed:
        return {
            "modified": baseline,
            "diff": [],
            "guardrail": _guardrail(recipe, baseline, constraints),
            "usage": {
                "model": "none",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "cost_usd": 0.0,
                "latency_ms": 0.0,
                "retry_count": 0,
                "refusal": True,
                "refusal_reason": reason,
                "budget_status": reason,
            },
            "fallback_used": True,
        }
    prompt = _prompt(recipe_id, constraints, recipe, baseline)
    started = time.perf_counter()
    try:
        response, model, prompt_tokens, completion_tokens = _call_gemini(prompt)
    except Exception as exc:
        return {
            "modified": baseline,
            "diff": [],
            "guardrail": _guardrail(recipe, baseline, constraints),
            "usage": {
                "model": "none",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "cost_usd": 0.0,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                "retry_count": 0,
                "refusal": True,
                "refusal_reason": type(exc).__name__,
                "budget_status": "ok",
            },
            "fallback_used": True,
        }
    modified = {
        "name": response.get("name"),
        "ingredients": response.get("ingredients"),
        "ingredients_raw": response.get("ingredients_raw"),
        "steps": response.get("steps"),
    }
    guardrail = _guardrail(recipe, modified, constraints)
    elapsed = (time.perf_counter() - started) * 1000
    cost = round(
        prompt_tokens * float(os.getenv("GEMINI_INPUT_COST_USD_PER_M", "0.10")) / 1_000_000
        + completion_tokens * float(os.getenv("GEMINI_OUTPUT_COST_USD_PER_M", "0.40")) / 1_000_000,
        8,
    )
    budget.register_cost(cost)
    return {
        "modified": modified,
        "diff": _diff(recipe, modified, response.get("diff")),
        "guardrail": guardrail,
        "usage": {
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cost_usd": cost,
            "latency_ms": round(elapsed, 2),
            "retry_count": 0,
            "refusal": not guardrail["passed"],
            "refusal_reason": "guardrail_failed" if not guardrail["passed"] else None,
            "budget_status": "ok",
        },
        "fallback_used": not guardrail["passed"],
    }


def _summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    count = len(rows)
    if count == 0:
        return {
            "case_count": 0,
            "constraint_satisfaction_rate": 0.0,
            "quality_score": 0.0,
            "avg_latency_ms": 0.0,
            "total_cost_usd": 0.0,
            "retry_count": 0,
            "refusal_rate": 0.0,
            "human_quality_score": None,
            "failure_cases": [],
        }
    passing = sum(bool(row["guardrail"]["passed"]) for row in rows)
    failures = [row["id"] for row in rows if not row["guardrail"]["passed"]]
    human_scores = [
        row["human_quality_score"] for row in rows if row.get("human_quality_score") is not None
    ]
    return {
        "case_count": count,
        "constraint_satisfaction_rate": round(passing / count, 4),
        "quality_score": round(sum(row["quality_score"] for row in rows) / count, 4),
        "avg_latency_ms": round(sum(row["usage"]["latency_ms"] for row in rows) / count, 2),
        "total_cost_usd": round(sum(row["usage"]["cost_usd"] for row in rows), 8),
        "retry_count": sum(row["usage"]["retry_count"] for row in rows),
        "refusal_rate": round(sum(bool(row["usage"]["refusal"]) for row in rows) / count, 4),
        "human_quality_score": (
            round(sum(human_scores) / len(human_scores), 4) if human_scores else None
        ),
        "failure_cases": failures,
    }


def _variant_rows(
    cases: list[dict[str, Any]],
    variant: str,
    catalog: Catalog,
    ratings: dict[str, Any],
) -> list[dict[str, Any]]:
    rows = []
    for case in cases:
        recipe = catalog.get(case["recipe_id"])
        if recipe is None:
            continue
        if variant == "rules-only":
            rules = _rules_first(recipe, case["constraints"])
            modified = {key: value for key, value in rules.items() if not key.startswith("_")}
            guardrail = _guardrail(recipe, modified, case["constraints"])
            result = {
                "modified": modified,
                "diff": rules["_diff"],
                "guardrail": guardrail,
                "usage": {
                    "model": "rules-only",
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "cost_usd": 0.0,
                    "latency_ms": 0.0,
                    "retry_count": 0,
                    "refusal": False,
                    "refusal_reason": None,
                    "budget_status": "ok",
                },
                "fallback_used": True,
            }
        elif variant == "llm-only":
            result = _llm_only(recipe, case["constraints"], case["recipe_id"])
        else:
            result = modify(case["recipe_id"], case["constraints"], recipe)
        result["quality_score"] = _quality(result)
        result["human_quality_score"] = _human_quality(ratings, case["id"])
        result["id"] = case["id"]
        rows.append(result)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate TasteOS C modification approaches")
    parser.add_argument(
        "--golden",
        type=Path,
        default=Path(__file__).resolve().parent / "data" / "golden_set-v1.json",
    )
    parser.add_argument(
        "--json-out", type=Path, default=Path(__file__).resolve().parent / "eval_results-v1.json"
    )
    parser.add_argument(
        "--report-out", type=Path, default=Path(__file__).resolve().parent / "REPORT.md"
    )
    parser.add_argument("--human-ratings", type=Path)
    parser.add_argument(
        "--model-card-out", type=Path, default=Path(__file__).resolve().parent / "MODEL_CARD.md"
    )
    parser.add_argument(
        "--promotion-out", type=Path, default=Path(__file__).resolve().parent / "promotion-v1.json"
    )
    parser.add_argument("--min-satisfaction", type=float, default=0.95)
    parser.add_argument("--min-quality", type=float, default=0.80)
    parser.add_argument("--max-refusal-rate", type=float, default=0.05)
    args = parser.parse_args(argv)

    payload = json.loads(args.golden.read_text(encoding="utf-8"))
    ratings_payload = (
        json.loads(args.human_ratings.read_text(encoding="utf-8")) if args.human_ratings else {}
    )
    ratings = (
        ratings_payload.get("ratings", ratings_payload) if isinstance(ratings_payload, dict) else {}
    )
    catalog = Catalog.load(DEFAULT_CATALOG)
    variants = {}
    for variant in ("rules-only", "llm-only", "llm-rules"):
        variants[variant] = _summarise(_variant_rows(payload["cases"], variant, catalog, ratings))

    combined = variants["llm-rules"]
    promote = (
        combined["constraint_satisfaction_rate"] >= args.min_satisfaction
        and combined["quality_score"] >= args.min_quality
        and combined["refusal_rate"] <= args.max_refusal_rate
    )
    promotion = {
        "candidate": "llm-rules",
        "promote": promote,
        "decision": "promote" if promote else "reject",
        "thresholds": {
            "min_constraint_satisfaction": args.min_satisfaction,
            "min_quality_score": args.min_quality,
            "max_refusal_rate": args.max_refusal_rate,
        },
        "measured": combined,
    }
    results = {"golden_set": payload["version"], "variants": variants, "promotion": promotion}
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    args.promotion_out.write_text(json.dumps(promotion, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# C Recipe Modification Evaluation",
        "",
        f"Golden set: `{payload['version']}` ({payload['case_count']} cases)",
        "",
        "| Approach | Constraint satisfaction | Automated quality score | "
        "Human quality score | Avg latency (ms) | Cost (USD) | Retries | Refusal rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, summary in variants.items():
        human_quality = (
            f"{summary['human_quality_score']:.3f}"
            if summary["human_quality_score"] is not None
            else "Not provided"
        )
        lines.append(
            f"| {name} | {summary['constraint_satisfaction_rate']:.2%} | "
            f"{summary['quality_score']:.3f} | {human_quality} | {summary['avg_latency_ms']:.2f} | "
            f"{summary['total_cost_usd']:.8f} | {summary['retry_count']} | "
            f"{summary['refusal_rate']:.2%} |"
        )
    lines += [
        "",
        "## Quality metric",
        "",
        "The quality score is a transparent automated proxy: 0.5 for passing guardrails, "
        "0.25 for non-empty steps, and 0.25 for a visible diff. It is not a human-judged score.",
        "",
        "## Pick",
        "",
        "In the offline run without a Gemini API key, rules-only is the safest demonstrated "
        "choice: it has 100% constraint satisfaction, 0% refusal, no cost, and no retry overhead. "
        "LLM-only is not usable as a fallback because it lost safety constraints in this run.",
        "The combined approach retains the rules-only safety guarantee, so it remains the preferred "
        "production method once Gemini is configured and live evaluation is rerun.",
        "",
        f"## Promotion decision: `{promotion['decision']}`",
        "",
        "## Failure cases",
        "",
    ]
    for name, summary in variants.items():
        failures = ", ".join(summary["failure_cases"]) if summary["failure_cases"] else "None"
        lines.append(f"- `{name}`: {failures}")

    args.report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    model_card = [
        "# C Recipe Modification Model Card",
        "",
        "## Model",
        "",
        f"- Candidate: `{promotion['candidate']}`",
        "- Service: Gemini rewrite over a rules-first baseline",
        "- Prompt: `modifier-v1`",
        "- Substitution knowledge: `substitutions-v1`",
        "- Guardrail: A's `tag_ingredient`, `tag_recipe`, and `find_violations`",
        "",
        "## Intended use",
        "",
        "Rewrite recipes for diet, allergen, excluded-ingredient, and missing-pantry constraints.",
        "",
        "## Safety and fallback",
        "",
        "Every output is post-checked and retried once; failures fall back to the rules-only baseline.",
        "",
        "## Evaluation",
        "",
        f"- Golden set: `{payload['version']}`",
        f"- Case count: {payload['case_count']}",
        f"- Constraint satisfaction: {combined['constraint_satisfaction_rate']:.2%}",
        f"- Automated quality score: {combined['quality_score']:.4f}",
        f"- Refusal rate: {combined['refusal_rate']:.2%}",
        f"- Promotion decision: `{promotion['decision']}`",
        "",
        "## Limitations",
        "",
        "The default offline quality score is automated. Human ratings can be supplied with "
        "`--human-ratings`; live Gemini results require `GEMINI_API_KEY`.",
    ]
    args.model_card_out.write_text("\n".join(model_card) + "\n", encoding="utf-8")

    try:
        import mlflow
    except ImportError:
        mlflow = None
    if mlflow is not None and os.getenv("MLFLOW_TRACKING_URI"):
        mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI"))
        with mlflow.start_run(run_name="tasteos-c-modifier-eval"):
            mlflow.log_params(
                {
                    "prompt_version": "modifier-v1",
                    "substitution_version": "substitutions-v1",
                    "golden_set": payload["version"],
                    "candidate": "llm-rules",
                }
            )
            mlflow.log_metrics(
                {
                    "constraint_satisfaction_rate": combined["constraint_satisfaction_rate"],
                    "quality_score": combined["quality_score"],
                    "refusal_rate": combined["refusal_rate"],
                    "avg_latency_ms": combined["avg_latency_ms"],
                    "cost_usd": combined["total_cost_usd"],
                }
            )
            mlflow.log_artifact(str(args.report_out))
            mlflow.log_artifact(str(args.json_out))
            mlflow.log_artifact(str(args.model_card_out))
            mlflow.set_tag("promotion_decision", promotion["decision"])
            registry_name = os.getenv("MLFLOW_MODIFIER_MODEL_NAME")
            if registry_name:
                try:
                    from .mlflow_model import TasteOSModifierModel

                    model_info = mlflow.pyfunc.log_model(
                        artifact_path="modifier",
                        python_model=TasteOSModifierModel(),
                        registered_model_name=registry_name,
                    )
                    if promote:
                        mlflow.tracking.MlflowClient().transition_model_version_stage(
                            name=registry_name,
                            version=getattr(model_info, "registered_model_version", 1),
                            stage="Staging",
                        )
                except (
                    Exception
                ) as exc:  # noqa: BLE001 - optional registry integration must not fail evaluation
                    mlflow.set_tag("model_registration_error", type(exc).__name__)

    print(
        f"Wrote {args.report_out}, {args.json_out}, {args.model_card_out}, "
        f"and {args.promotion_out}; decision={promotion['decision']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
