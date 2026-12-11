### C Recipe Modification

C owns the Gemini modifier, prompt execution, rules-first substitutions, guardrails, budget controls,
the golden set, and approach comparison.

- `service.py` applies C's versioned rules first, calls Gemini for rewriting, retries once after a
  guardrail failure, and falls back to rules-only output on failure or budget limits.
- `substitutions.py` and `data/substitutions-v1.json` form the versioned substitution knowledge base.
- Guardrails re-run A's `tasteos_api.adapters.tagger` on every output.
- `build_golden_set.py` creates `data/golden_set-v1.json` with 60 recipe/constraint pairs.
- `evaluate.py` compares `rules-only`, `llm-only`, and `llm-rules`, then writes JSON and Markdown
  reports with constraint satisfaction, automated quality, latency, cost, retries, and refusals.

Run the C workflow from the repository root:

```bash
python -m genai.build_golden_set
python -m genai.evaluate
```

Set `GEMINI_API_KEY` to run live Gemini variants. The evaluator spaces live calls by at least
4.1 seconds by default to stay within a 15-requests-per-minute quota. Override that interval with
`--request-interval-seconds`; reported average latency includes the spacing delay. Cost controls:

- `GEMINI_REQUEST_COST_CEILING_USD` rejects a request when its returned cost exceeds the per-call ceiling.
- `GEMINI_DAILY_BUDGET_USD` stops Gemini calls after the UTC-daily process spend reaches the limit.

Prometheus surfaces retry/refusal/budget activity through
`tasteos_modify_retries_total`, `tasteos_modify_refusals_total`, and
`tasteos_modify_budget_shutdowns_total`.

Set `MLFLOW_TRACKING_URI` to log evaluation metrics and artifacts. Set `MLFLOW_MODIFIER_MODEL_NAME`
to register the C pyfunc candidate; a promotion decision of `promote` stages it as `Staging`.