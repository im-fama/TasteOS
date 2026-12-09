"""Pandera versions of the schema contracts. Owner: A.

Built from the same column list as schema.py, so there is one source of truth.
validate_processed runs these as an extra gate (`pandera_<table>` checks), giving
an industry-standard, column-by-column failure report next to our own checks.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pandera.pandas as pa

from . import schema

_DTYPES = {
    "int": "int64",
    "float": "float64",
    "bool": "bool",
    "datetime": "datetime64[ns]",
    "str": None,
    "list[str]": None,
}  # text/list columns are checked by content: pandas 2 and 3 store text differently


def _column(c: schema.Col) -> pa.Column:
    checks = []
    if c.min is not None:
        checks.append(pa.Check.ge(c.min))
    if c.max is not None:
        checks.append(pa.Check.le(c.max))
    if c.dtype == "list[str]":
        checks.append(
            pa.Check(
                lambda s: s.map(lambda v: isinstance(v, (list, np.ndarray))),
                element_wise=False,
                error="must be a list",
            )
        )
    if c.dtype == "str":
        checks.append(
            pa.Check(
                lambda s: s.map(lambda v: isinstance(v, str)),
                element_wise=False,
                error="must be text",
            )
        )
    return pa.Column(_DTYPES[c.dtype], checks=checks, nullable=c.nullable, coerce=False)


def build(table: str) -> pa.DataFrameSchema:
    cols = schema.TABLES[table]
    unique = ["recipe_id"] if table in ("recipes", "catalogue_extra") else ["user_id", "recipe_id"]
    return pa.DataFrameSchema(
        {c.name: _column(c) for c in cols},
        strict=True,
        ordered=True,
        unique=unique,
        name=f"{table} ({schema.SCHEMA_VERSION})",
    )


def validate(df: pd.DataFrame, table: str) -> tuple[bool, str]:
    """Return (passed, short message), collecting every failure, not just the first."""
    try:
        build(table).validate(df, lazy=True)
        return True, "matches pandera schema"
    except pa.errors.SchemaErrors as e:
        fc = e.failure_cases
        summary = fc.groupby(["column", "check"], dropna=False).size().reset_index(name="n").head(8)
        msg = "; ".join(f"{r.column}: {r.check} ({r.n})" for r in summary.itertuples())
        return False, f"{len(fc)} failures: {msg}"
