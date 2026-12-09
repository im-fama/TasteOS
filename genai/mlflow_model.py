"""Optional MLflow pyfunc wrapper for C's `modify` contract."""

from __future__ import annotations

from typing import Any


class TasteOSModifierModel:
    def load_context(self, context: Any) -> None:
        del context

    def predict(self, context: Any, model_input: Any) -> list[dict[str, Any]]:
        del context
        if hasattr(model_input, "to_dict"):
            rows = model_input.to_dict(orient="records")
        elif isinstance(model_input, list):
            rows = model_input
        else:
            rows = [model_input]

        from .service import modify

        output = []
        for row in rows:
            recipe = row["recipe"]
            output.append(
                modify(
                    int(row["recipe_id"]),
                    dict(row["constraints"]),
                    recipe,
                )
            )
        return output
