# Role C: Recipe Modification (GenAI)

**Aman** | Role C - GenAI/Recipe Modification Engineer | TasteOS | updated 11 Dec 2026

I owned the "modify recipes" part of TasteOS: turn a recipe and a set of diet, allergen, excluded-item or pantry constraints into a safe rewritten recipe, show exactly what changed, measure cost and quality, and keep the app working if the LLM is unavailable or over budget.

## At a glance

| Area | What was delivered |
|---|---|
| Modification service | Rules-first Gemini recipe modifier with structured JSON, visible diff, guardrail result, usage data and fallback result |
| Substitutions | Versioned `substitutions-v1` knowledge base for diet and allergen replacements |
| Guardrails | Post-check using A's shared tagger for diets, allergens, excluded items and missing-pantry items |
| Reliability | One guardrail/JSON retry, rules-only fallback for Gemini failure or cost shutdown |
| Cost controls | Configurable per-request cost ceiling and UTC-daily process budget |
| Evaluation | 60-case golden set comparing rules-only, LLM-only and combined approaches |
| Prompt control | Repo-stored versioned prompt with SHA-256 hash logged in the response |
| Reporting | JSON results, Markdown report, model card and promotion decision |
| MLflow integration | Optional run logging, metrics/artifacts, pyfunc registration and Staging integration |
| Monitoring | Prometheus tokens, cost, retries, refusals, budget shutdowns and modification outcomes |
| Testing | Mocked-LLM, guardrail, budget, retry, golden-set and API coverage; final verification passed 47 backend tests, Ruff and OpenAPI freshness |

## 1. Assigned scope

The team task breakdown assigned C responsibility for:

- a substitution knowledge base for diet and allergen swaps;
- a modification service that returns safe structured output and a diff;
- guardrails that re-check the result against A's diet and allergen tagger;
- "cook with what I have" substitutions for missing pantry items;
- prompt and model versioning;
- a golden evaluation set of 50-100 cases;
- comparisons of rules-only, LLM and combined approaches;
- token, cost, latency, retry and refusal instrumentation;
- fallback behavior when the LLM is unavailable or over budget;
- tests and C's section of the final report.

I implemented the C code in [`genai/`](genai/) and integrated it with D's `/modify` API.

## 2. Rules-first modification service

[`service.py`](genai/service.py) exposes `modify(recipe_id, constraints, recipe)` for D's adapter contract.

The service:

1. builds a rules-only baseline from the original recipe;
2. identifies forbidden diet categories and allergens with A's tagger;
3. removes or replaces excluded, missing and forbidden ingredients;
4. updates the recipe steps where substitutions affect the method;
5. sends the original recipe plus the rules baseline to Gemini as context;
6. validates Gemini's JSON and post-checks the final ingredients and steps;
7. returns the modified recipe, before/after diff and usage metadata.

The modifier understands diets (vegan, vegetarian, pescatarian, gluten-free, dairy-free, egg-free, nut-free and halal), allergies (gluten, dairy, egg, peanut, tree nut, soy, fish, shellfish and sesame), explicit excluded ingredients and missing-pantry ingredients.

For each forbidden or unavailable ingredient, the rules code searches the curated knowledge base for a safe candidate. A candidate is accepted only if it is not excluded or missing and does not introduce one of the forbidden categories.

## 3. Versioned substitution knowledge base

The C substitution knowledge is stored in [`substitutions-v1.json`](genai/data/substitutions-v1.json) and loaded through [`substitutions.py`](genai/substitutions.py).

This gives the system one reproducible source for swaps instead of hard-coding replacements in multiple places. The knowledge base is versioned as `substitutions-v1`, and the complete modifier version is exposed as `gemini-prompt-v1+substitutions-v1`.

The rules baseline also remains available when Gemini is down, so C does not make recipe modification unavailable solely because an external API fails.

## 4. Guardrail and retry behavior

Every Gemini result, including the rules fallback, is post-checked by [`_guardrail`](genai/service.py). The guardrail re-runs A's tagger and checks:

- every requested diet;
- every user allergy;
- explicitly excluded ingredients;
- ingredients marked as missing;
- missing or invalid modified steps;
- presence of a usable ingredient list.

The guardrail normalizes the result and reports the exact violations. If Gemini returns invalid JSON or an unsafe result:

- C retries Gemini once;
- the retry includes the previous guardrail violations in the prompt;
- if the second attempt also fails, C returns the rules-only baseline;
- the API response marks `fallback_used`, includes a human-readable notice and records the refusal reason.

This makes the rules baseline the safety guarantee: Gemini improves the wording and quantities, but it does not have final authority.

## 5. Prompt and structured output

The prompt is stored in [`modifier-v1.txt`](genai/prompts/modifier-v1.txt). It gives Gemini:

- the recipe ID;
- the requested constraints;
- the original recipe;
- the required rules-first baseline;
- the exact JSON response schema;
- a rule that no removed or excluded ingredient may be re-added.

Each successful or fallback result includes the prompt version and SHA-256 prompt hash, making it possible to trace an output to the exact prompt implementation.

The visible diff supports `replace`, `remove`, `add` and `step_change` actions. D's UI renders this diff and C's guardrail result.

## 6. Cost controls and monitoring

[`budget.py`](genai/budget.py) implements C's process-local Gemini cost protections:

- `GEMINI_REQUEST_COST_CEILING_USD` limits a single response's cost;
- `GEMINI_DAILY_BUDGET_USD` applies a UTC-daily process budget;
- spent cost is calculated from Gemini token usage;
- when a limit is hit, Gemini is skipped and the rules-only result is returned.

The usage object records model name, prompt tokens, completion tokens, cost, latency, retry count, refusal state and reason, budget state, prompt version and prompt hash.

C's metric names fit E's Prometheus/Grafana stack:

- `tasteos_modify_retries_total`;
- `tasteos_modify_refusals_total`;
- `tasteos_modify_budget_shutdowns`;
- `tasteos_llm_tokens_total`;
- `tasteos_llm_cost_usd_total`;
- `tasteos_llm_fallback_total`.

The app also exposes modification request count and latency, including modifier version, guardrail pass/fail and fallback labels.

## 7. Golden-set evaluation

C created [`golden_set-v1.json`](genai/data/golden_set-v1.json) with 60 recipe/constraint cases. [`evaluate.py`](genai/evaluate.py) compares:

| Approach | Constraint satisfaction | Automated quality | Cost | Refusal rate |
|---|---:|---:|---:|---:|
| Rules-only | 100.00% | 0.833 | USD 0.00000000 | 0.00% |
| LLM-only | 80.00% | 0.725 | USD 0.00922350 | 20.00% |
| Combined, LLM + rules | 100.00% | 0.842 | USD 0.01077220 | 5.00% |

The quality number is an automated transparent proxy: 0.5 for a passing guardrail, 0.25 for non-empty steps and 0.25 for a visible diff. It is not a human taste or cooking-quality judge.

The live evaluation used `gemini-3.5-flash-lite` on 60 cases, with requests paced at 4.1 seconds to respect the configured API quota. The combined approach passed every constraint check and met the configured promotion thresholds. Its 5% fallback/refusal rate comprises two API-unavailable cases and one guardrail retry failure; the rules baseline preserved constraint satisfaction in all cases. These rates include operational fallbacks, not only provider-declared safety refusals. Human taste/quality ratings were not provided.

Evaluation writes [`eval_results-v1.json`](genai/eval_results-v1.json), [`REPORT.md`](genai/REPORT.md), [`MODEL_CARD.md`](genai/MODEL_CARD.md) and [`promotion-v1.json`](genai/promotion-v1.json).

The live promotion decision is `promote` at the configured thresholds: 100% constraint satisfaction, 0.8417 automated quality and 5% fallback/refusal rate (maximum 5%). This is not a human-quality sign-off.

## 8. MLflow and live Gemini integration

The evaluation script supports optional MLflow run logging and artifact logging. It can also register the C pyfunc candidate and move a promotable candidate to `Staging`.

The live server integration was completed by configuring `MODIFIER_BACKEND=python:genai.service:modify`. E supplied the server secret and D wired C's response into `/modify`.

Google retired the original `gemini-2.5-flash` model for newly created keys, so C moved the default to `gemini-3.5-flash-lite`. A live server rewrite was measured at about 1,900 tokens, USD 0.0004 and about 2 seconds. Free-tier limits reported for the demo environment were 15 requests per minute and 250,000 input tokens per minute; the daily limit was not confirmed. API failures or budget limits fall back to the rules-only rewrite.

## 9. Tests

C added and verified tests for:

- the A tagger used in C's guardrail;
- vegan, halal and gluten-free constraint violations;
- structured modified output and fallback;
- rules-only, mocked-LLM and guardrail behavior;
- per-request and daily budgets;
- golden-set generation and approach comparison;
- `/modify` diff, guardrail and metric fields;
- `/modify` timeout fallback.

The final backend verification passed 47 tests, Ruff and OpenAPI contract freshness. C's code is exercised through D's API tests as well as C's own evaluation tests.

## 10. Demo contribution

In the demo, C owns the modification moment:

1. open a recipe in the app;
2. choose gluten-free or another diet/allergen constraint;
3. show the before/after diff;
4. show the guardrail's pass result;
5. show prompt/model, tokens and cost;
6. explain that Gemini is a rewriter, not the safety decision-maker;
7. if the key, model or budget fails, show the rules-only fallback notice.

## 11. Remaining limitations

- The live API-key golden-set rerun completed and the combined candidate met the configured promotion thresholds.
- Human cooking-quality scores are not yet supplied, so the model card relies on an automated proxy; human ratings remain required for final judged quality sign-off.
- The promotion result is threshold-based and includes operational API fallbacks in its refusal-rate measure.
- Gemini cost and latency vary by provider and network.
- The substitution knowledge base is curated and versioned, not a learned substitution model.
- The daily budget is process-local rather than shared across every server process or a distributed worker pool.

## 12. Integration with the team

- **A:** C uses A's shared diet/allergen tagger for both rules and post-generation guardrails.
- **B:** C receives the chosen recipe from D and does not change B's ranking model.
- **D:** D's `/modify` endpoint calls C's service and displays the diff, guardrail, notice and usage fields.
- **E:** C exports Prometheus values that E displays and D surfaces in `/health` and `/metrics`.
