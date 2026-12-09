"""Demo helper: copy the raw Food.com files and corrupt them, so the validation
gate can be shown catching a bad file (demo section 1, presenter A).

    python scripts/make_bad_file.py --dst /tmp/bad_raw
    python -m tasteos_data.validate raw --raw-dir /tmp/bad_raw \
        --report-dir /tmp/bad_report   # -> FAILED, exit 1

What it breaks (each one maps to a named check):
  - 5% of ratings set to 9                -> rating_in_0_to_5
  - 3% of ingredient lists made unreadable -> ingredients_parseable
  - 2% of review dates replaced by text    -> interactions.date_parseable
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--src", default="raw")
ap.add_argument("--dst", default="/tmp/bad_raw")
ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()

rng = np.random.default_rng(a.seed)
src, dst = Path(a.src), Path(a.dst)
dst.mkdir(parents=True, exist_ok=True)

r = pd.read_csv(src / "RAW_recipes.csv")
i = pd.read_csv(src / "RAW_interactions.csv")

i.loc[rng.random(len(i)) < 0.05, "rating"] = 9
r.loc[rng.random(len(r)) < 0.03, "ingredients"] = "['flour', 'sugar'"  # missing closing bracket
i.loc[rng.random(len(i)) < 0.02, "date"] = "yesterday"

r.to_csv(dst / "RAW_recipes.csv", index=False)
i.to_csv(dst / "RAW_interactions.csv", index=False)
print(f"wrote corrupted copies to {dst}/")
