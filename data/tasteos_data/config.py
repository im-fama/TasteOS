from __future__ import annotations

from pathlib import Path

import yaml

DATA_DIR = Path(__file__).resolve().parents[1]


def load_params(path: str | Path | None = None) -> dict:
    path = Path(path) if path else DATA_DIR / "params.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)
