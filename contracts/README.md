# contracts/
Frozen interfaces. Changing one needs a PR that edits the contract file and its stub together,
reviewed by the consuming role.

- `metrics.md` - Prometheus metric names (E)
- `data_schema.md` - processed dataset schema, data-v1 (A)
- `app_api.md` + `openapi.json` - REST API, auth, feedback export format, what the app reads from data-v1 (D)
- `recommend.md` - recommend() signature (B; drafted by D, B to confirm)
- `modify.md` - modify() signature (C; drafted by D, C to confirm)
- Add here: `training_cli.md` (B)
