"""Write the OpenAPI contract to contracts/openapi.json.

    python -m tasteos_api.openapi_export            # write
    python -m tasteos_api.openapi_export --check    # CI: fail if out of date
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CONTRACT = REPO_ROOT / "contracts" / "openapi.json"


def render() -> str:
    from .config import Settings
    from .main import create_app

    spec = create_app(Settings(seed_demo=False)).openapi()
    return json.dumps(spec, indent=2, sort_keys=True) + "\n"


def main() -> int:
    text = render()
    if "--check" in sys.argv:
        current = CONTRACT.read_text(encoding="utf-8") if CONTRACT.exists() else ""
        if current != text:
            print("contracts/openapi.json is out of date: run python -m tasteos_api.openapi_export")
            return 1
        print("contracts/openapi.json is up to date")
        return 0
    CONTRACT.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT.write_text(text, encoding="utf-8")
    print(f"wrote {CONTRACT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
