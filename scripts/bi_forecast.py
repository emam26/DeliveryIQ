"""Small, dependency-free monthly demand forecast with temporal holdout.

Demand means orders placed, not delivered-only orders. First/last observed months
are excluded upstream. A contiguous series is required; gaps are never zero-filled.
"""

from __future__ import annotations

from statistics import fmean
from typing import Any


def month_number(month: str) -> int:
    year, value = month.split("-")
    if len(year) != 4 or len(value) != 2 or not 1 <= int(value) <= 12:
        raise ValueError("Invalid YYYY-MM")
    return int(year) * 12 + int(value) - 1


def next_month(month: str) -> str:
    number = month_number(month) + 1
    return f"{number // 12:04d}-{number % 12 + 1:02d}"


def predict(history: list[int], model: str) -> float:
    if model == "naive":
        return float(history[-1])
    if model == "moving_average_3":
        return fmean(history[-3:])
    if model == "seasonal_naive_12":
        return float(history[-12])
    raise ValueError("Unknown model")


def errors(actual: list[int], predicted: list[float]) -> dict:
    differences = [abs(a - p) for a, p in zip(actual, predicted, strict=True)]
    return {
        "mae": round(fmean(differences), 4),
        "wape": round(sum(differences) / sum(actual), 6) if sum(actual) else None,
        "observations": len(actual),
    }


def forecast(monthly: list[dict[str, Any]]) -> dict:
    """Select on six pre-holdout folds; assess on the last three unseen folds.

    Each fold uses actual observations strictly before its target. The last
    three months are untouched during selection, not a random train/test split.
    """
    series = sorted(monthly, key=lambda row: row["month"])
    months = [row["month"] for row in series]
    values = [row["orders"] for row in series]
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError("Invalid monthly demand")
    if any(month_number(b) - month_number(a) != 1 for a, b in zip(months, months[1:])):
        raise ValueError("Demand months are duplicated or non-contiguous")
    if len(values) < 15:
        return {"status": "insufficient_history", "observations": len(values)}
    holdout_start = len(values) - 3
    validation_start = max(6, holdout_start - 6)
    models = ["naive", "moving_average_3"]
    if validation_start >= 12:
        models.append("seasonal_naive_12")
    validation = {}
    for model in models:
        predictions = [predict(values[:i], model) for i in range(validation_start, holdout_start)]
        validation[model] = errors(values[validation_start:holdout_start], predictions)
    selected = min(models, key=lambda model: (validation[model]["mae"], models.index(model)))
    holdout = {}
    for model in models:
        predictions = [predict(values[:i], model) for i in range(holdout_start, len(values))]
        holdout[model] = errors(values[holdout_start:], predictions)
    return {
        "status": "evaluated",
        "selected_model": selected,
        "validation": validation,
        "holdout": holdout,
        "holdout_rows": [
            {"month": months[i], "actual": values[i],
             "predicted": round(predict(values[:i], selected), 4)}
            for i in range(holdout_start, len(values))
        ],
        "next_month": next_month(months[-1]),
        "next_orders": round(predict(values, selected), 4),
        "history": series,
    }
