# TasteOS demo script (Sat Dec 12, about 15 minutes)

D runs the demo and hands over to each owner for their part. Times are targets; the total
is 15 minutes with about a minute of slack.

## Before the demo (Fri evening and 30 min before)

- [ ] EC2 is up: `http://<ec2-ip>:8080` (app), `:3000` (Grafana), `:5000` (MLflow).
- [ ] `/api/health` shows `"status": "ok"`, recommender `backend: mlflow` with
      `version: tasteos-recommender:v<N>` (same N as Production in MLflow), modifier
      `python:genai.service:modify`, and `catalog_recipes` around 49,000 (full data-v1).
- [ ] Reset the demo personas so nobody else's clicks show up (re-seed or a fresh DB volume).
- [ ] Browser: one window, zoom 110%, tabs in this order: app landing, Grafana dashboard,
      MLflow experiments, GitHub Actions, terminal (SSH to EC2).
- [ ] Backup video is on the laptop desktop (recorded Fri afternoon). If the network fails,
      play it and narrate.
- [ ] Phone on silent, notifications off.

## Run of show

| # | Min | Who | What to show | Say |
|---|---|---|---|---|
| 1 | 0:00-2:00 | A | Problem statement, Food.com dataset (49k recipes, 786k ratings), DVC pipeline graph (`dvc dag`), a validation run rejecting a bad file (`make_bad_file.py`) | "Bad data never reaches the model." |
| 2 | 2:00-4:00 | B | MLflow: 4 approaches compared, why the hybrid won, registry versions | "Production is version N; every run logs the data version." |
| 3 | 4:00-7:00 | **D** | Live app, see below | "A real product, not a notebook." |
| 4 | 7:00-9:00 | C | In the app: gluten-free version of a recipe, the diff, the safety check, tokens and cost | "The LLM is checked by a guardrail; if it is down we fall back to rules." |
| 5 | 9:00-10:30 | E | Push a small change, CI runs every test suite (incl. the app's Playwright journey), the app redeploys | "One push, everything is tested and deployed." |
| 6 | 10:30-12:00 | E | Grafana: request rate, p95 latency, errors, LLM cost, drift status, click-through rate | "These numbers come from the app you just saw." |
| 7 | 12:00-15:00 | A + E + B | Inject shifted cohort, drift alert, retrain, promote (or reject the weak model), redeploy, one-command rollback | "The feedback you saw me give is what retrains the model." |

## Section 3: live app (D, 3 minutes)

1. **Landing page** (10 s). "TasteOS recommends recipes for your taste, your diet and what's
   in your kitchen." Scroll once to show the real popular dishes and the "Every pick comes with a reason" example.
2. **Sign up a new vegan user** (60 s). *Create a free account* → name, email, password → onboarding:
   tick **Vegan**, allergy **Tree nut**, cuisines **Indian** and **Thai** → pantry: add
   *chickpeas, coconut milk, spinach, rice, onion, garlic* → *Start cooking*.
   - Shortcut if time is short: *Try a demo account* → **Vera** (same profile, already set up).
3. **Personalised feed** (45 s). Point at the top pick and its reasons: "Matches 4 of 7
   ingredients in your pantry", "Fits your vegan diet", "You like Indian food".
   Skip one recipe with ✕ ("that's feedback too"), heart another.
4. **Explore** (30 s). Search *chicken*: zero results because **Fits my diet** is on, the app
   never shows a vegan meat. Turn it off: chicken recipes appear, each marked *Can be made vegan*.
5. **Open a recipe and rate it** (30 s). Pantry ticks on the ingredients, tap a method step,
   give 5 stars → "Thanks, this trains the next model." Hand over to C on this page for
   *Make it work for me*.
6. **Proof it's captured** (15 s, optional). `GET /api/feedback/stats` or the Grafana feedback
   panel: the click, skip, save and rating just made.

## If something breaks

| Problem | Do this |
|---|---|
| Feed is empty | Pantry or diet too strict: use Vera instead. |
| `/modify` slow or failing | The app falls back to the rules-only rewrite with a notice; say so and continue. |
| Real model down | `/health` shows `degraded`, the feed still works (mock fallback, `+fallback` in the footer). Say so. |
| EC2 down | Run `docker compose up -d` on the laptop (same images) or play the backup video. |

## Backup video (record Fri afternoon)

OBS or the Windows Game Bar (Win+Alt+R), 1920x1080, browser at 110% zoom. Record sections 3
and 4 in one take on the deployed app, then Grafana and MLflow. Keep it under 6 minutes.
