# C Recipe Modification Evaluation

Golden set: `golden-set-v1` (60 cases)

| Approach | Constraint satisfaction | Automated quality score | Human quality score | Avg latency (ms) | Cost (USD) | Retries | Refusal rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| rules-only | 100.00% | 0.846 | Not provided | 0.00 | 0.00000000 | 0 | 0.00% |
| llm-only | 61.67% | 0.558 | Not provided | 1.73 | 0.00000000 | 0 | 100.00% |
| llm-rules | 100.00% | 0.846 | Not provided | 3.01 | 0.00000000 | 0 | 100.00% |

## Quality metric

The quality score is a transparent automated proxy: 0.5 for passing guardrails, 0.25 for non-empty steps, and 0.25 for a visible diff. It is not a human-judged score.

## Pick

In the offline run without a Gemini API key, rules-only is the safest demonstrated choice: it has 100% constraint satisfaction, 0% refusal, no cost, and no retry overhead. LLM-only is not usable as a fallback because it lost safety constraints in this run.
The combined approach retains the rules-only safety guarantee, so it remains the preferred production method once Gemini is configured and live evaluation is rerun.

## Promotion decision: `reject`

## Failure cases

- `rules-only`: None
- `llm-only`: golden-002, golden-003, golden-005, golden-006, golden-009, golden-011, golden-015, golden-021, golden-022, golden-026, golden-028, golden-029, golden-030, golden-033, golden-036, golden-039, golden-040, golden-041, golden-045, golden-046, golden-049, golden-051, golden-056
- `llm-rules`: None
