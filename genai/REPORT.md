# C Recipe Modification Evaluation

Golden set: `golden-set-v1` (60 cases)

Evaluation: live Gemini (`gemini-3.5-flash-lite`), run at `2026-12-11T20:42:10+00:00` UTC; requests paced at 4.10 seconds minimum.

| Approach | Constraint satisfaction | Automated quality score | Human quality score | Avg latency (ms) | Cost (USD) | Retries | Fallback / refusal rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| rules-only | 100.00% | 0.833 | Not provided | 0.00 | 0.00000000 | 0 | 0.00% |
| llm-only | 80.00% | 0.725 | Not provided | 4174.63 | 0.00922350 | 0 | 20.00% |
| llm-rules | 100.00% | 0.842 | Not provided | 4558.00 | 0.01077220 | 2 | 5.00% |

## Quality metric

The quality score is a transparent automated proxy: 0.5 for passing guardrails, 0.25 for non-empty steps, and 0.25 for a visible diff. It is not a human-judged score.
Fallback / refusal rate counts outputs marked as refusals by the service, including API errors, budget cutoffs, and guardrail failures; it is not limited to explicit provider safety refusals.
Average latency includes the configured minimum request-spacing delay.
No human quality ratings were provided for this run.

## Pick

This live run evaluated Gemini model `gemini-3.5-flash-lite`. The combined approach met the configured promotion thresholds. See the measured results and failure cases below.

## Promotion decision: `promote`

## Failure cases

- `rules-only`: None
- `llm-only`: golden-002, golden-003, golden-009, golden-021, golden-022, golden-029, golden-030, golden-039, golden-040, golden-041, golden-049, golden-051
- `llm-rules`: None

## Fallback / refusal reasons

- `rules-only`: None
- `llm-only`: HTTPError: 4, guardrail_failed: 8
- `llm-rules`: guardrail_retry_failed: 1, llm_unavailable: 2
