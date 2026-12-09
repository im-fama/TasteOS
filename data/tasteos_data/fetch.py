"""Download every raw source reproducibly (no manual clicking). Owner: A.

  python -m tasteos_data.fetch foodcom    # Kaggle API -> raw/RAW_*.csv
  python -m tasteos_data.fetch indian     # Kaggle API -> raw/external/*.csv
  python -m tasteos_data.fetch themealdb  # JSON API -> raw/external/*.json
  python -m tasteos_data.fetch all

Kaggle sources need an API token: put kaggle.json in ~/.kaggle/ or set
KAGGLE_USERNAME and KAGGLE_KEY (never commit them). After a fetch, version the
files with DVC (`dvc add raw/...` then `dvc push`); teammates then use `dvc pull`
and never download by hand. Dataset ids live in params.yaml under `sources`.

TheMealDB uses its public test key "1" and is small (~300 meals), so it can run on
a schedule to show API ingestion; the fetch writes a timestamp and a hash.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import string
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from .config import load_params


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def kaggle_download(slug: str, filename: str, dest: Path) -> Path:
    if shutil.which("kaggle") is None:
        sys.exit(
            "The kaggle CLI is missing: pip install kaggle, then add your API token"
            " (see module docstring)."
        )
    dest.mkdir(parents=True, exist_ok=True)
    cmd = [
        "kaggle",
        "datasets",
        "download",
        "-d",
        slug,
        "-f",
        filename,
        "-p",
        str(dest),
        "--force",
    ]
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=True)
    zipped = dest / f"{filename}.zip"
    if zipped.exists():  # Kaggle zips large single files
        with zipfile.ZipFile(zipped) as z:
            z.extractall(dest)
        zipped.unlink()
    out = dest / filename
    if not out.exists():
        sys.exit(
            f"Download finished but {out} is missing; check the file name in"
            " params.yaml sources."
        )
    print(f"  {out}  {out.stat().st_size / 1e6:.1f} MB  sha256={sha256(out)[:16]}...")
    return out


def fetch_foodcom(src: dict, raw: Path) -> None:
    for f in src["files"]:
        kaggle_download(src["kaggle"], f, raw)


def fetch_indian(src: dict, raw: Path) -> None:
    kaggle_download(src["kaggle"], src["file"], raw / "external")


def fetch_themealdb(src: dict, raw: Path) -> Path:
    meals, seen = [], set()
    for letter in string.ascii_lowercase:
        url = f"{src['base_url']}/search.php?f={letter}"
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.load(r)
        for m in data.get("meals") or []:
            if m["idMeal"] not in seen:
                seen.add(m["idMeal"])
                meals.append(m)
        time.sleep(0.2)  # be polite to a free API
    out = raw / "external" / "themealdb_meals.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": src["base_url"],
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_meals": len(meals),
        "meals": meals,
    }
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"  {out}  {len(meals)} meals  sha256={sha256(out)[:16]}...")
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("source", choices=["foodcom", "indian", "themealdb", "all"])
    ap.add_argument("--raw-dir", default="raw")
    a = ap.parse_args(argv)
    src, raw = load_params()["sources"], Path(a.raw_dir)
    if a.source in ("foodcom", "all"):
        fetch_foodcom(src["foodcom"], raw)
    if a.source in ("indian", "all"):
        fetch_indian(src["indian"], raw)
    if a.source in ("themealdb", "all"):
        fetch_themealdb(src["themealdb"], raw)
    print("Next: dvc add raw/RAW_recipes.csv raw/RAW_interactions.csv raw/external && dvc" " push")


if __name__ == "__main__":
    main()
