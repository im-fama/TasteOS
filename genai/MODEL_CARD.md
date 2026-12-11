# C Recipe Modification Model Card

## Model

- Candidate: `llm-rules`
- Service: Gemini rewrite over a rules-first baseline
- Prompt: `modifier-v1`
- Substitution knowledge: `substitutions-v1`
- Guardrail: A's `tag_ingredient`, `tag_recipe`, and `find_violations`

## Intended use

Rewrite recipes for diet, allergen, excluded-ingredient, and missing-pantry constraints.

## Safety and fallback

Every output is post-checked and retried once; failures fall back to the rules-only baseline.

## Evaluation

- Golden set: `golden-set-v1`
- Case count: 60
- Evaluation mode: `live`
- Gemini model: `gemini-3.5-flash-lite`
- Evaluation timestamp (UTC): `2026-12-11T20:42:10+00:00`
- Request interval (seconds): 4.1
- Constraint satisfaction: 100.00%
- Automated quality score: 0.8417
- Human quality score: Not provided
- Refusal rate: 5.00%
- Promotion decision: `promote`

## Limitations

The automated quality score is a proxy, not a cooking-quality judgment. Human ratings can be supplied with `--human-ratings`; live Gemini results require `GEMINI_API_KEY`.
