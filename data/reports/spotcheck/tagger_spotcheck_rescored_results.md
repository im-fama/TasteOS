# Diet tagger spot-check

> **Branch rule:** do not merge into `main` until the last day. Push all code to `hafsa/data`.

100 recipes checked by hand (stratified: about 50% Food.com, 30% Indian Food, 20% TheMealDB).

Re-scored against the current rules, after fixing the unsafe errors found in this same sample: not an independent test.

| Flag | Labelled | Accuracy | Unsafe errors | Over-cautious errors |
|---|---|---|---|---|
| is_vegetarian | 100 | 100% | 0 | 0 |
| is_vegan | 100 | 100% | 0 | 0 |
| is_gluten_free | 100 | 100% | 0 | 0 |
| is_halal | 100 | 99% | 0 | 1 |

Unsafe = the tagger said the recipe fits the diet but it does not. This is the error that matters for users.
