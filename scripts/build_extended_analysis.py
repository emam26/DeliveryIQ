"""Build aggregate-only extended analysis from a validated Olist export.

No database access or additional dependencies. Outputs are local review artifacts;
publishing them requires separate review of evidence and redistribution terms.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import fmean
from typing import Any

MIN_GROUP = 30
SOURCE_FILES = {
    "order_delivery.csv",
    "monthly_delivery.csv",
    "regional_delivery.csv",
    "seller_delivery.csv",
    "category_delivery.csv",
    "review_delivery.csv",
    "source_provenance.csv",
    "validation_results.csv",
}
COUNT_FIELDS = (
    "source_order_count", "delivered_order_count", "eligible_order_count",
    "on_time_order_count", "late_order_count", "duration_eligible_order_count",
)
STATE = re.compile(r"^[A-Z]{2}$")
SHA = re.compile(r"^[0-9a-f]{64}$")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def count(value: Any) -> int:
    result = int(value)
    require(result >= 0, "Negative count")
    return result


def flag(value: str) -> bool:
    normalized = value.strip().lower()
    require(normalized in {"true", "false", "1", "0"}, "Invalid bit value")
    return normalized in {"true", "1"}


def ratio(n: int, d: int) -> float | None:
    return n / d if d else None


def month(value: str) -> str:
    if not value:
        return "(Missing month)"
    parsed = date.fromisoformat(value)
    require(parsed.day == 1, "Purchase month is not first of month")
    return parsed.strftime("%Y-%m")


def state(value: str) -> str:
    if not value:
        return "(Missing state)"
    require(bool(STATE.fullmatch(value)), "Invalid state code")
    return value


def numeric(value: str) -> float:
    result = float(value)
    require(math.isfinite(result) and result >= 0, "Invalid numeric metric")
    return result


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    left, right = math.floor(position), math.ceil(position)
    return ordered[left] + (ordered[right] - ordered[left]) * (position - left)


def load_exports(directory: Path) -> tuple[dict, dict[str, list[dict[str, str]]]]:
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    provenance = manifest["provenance"]
    require(provenance["validation_status"] in {"Passed", "Warning"}, "Invalid validation status")
    require(bool(SHA.fullmatch(provenance["source_manifest_sha256"])), "Invalid source manifest")
    entries = manifest["files"]
    names = [entry["filename"] for entry in entries]
    require(len(names) == len(SOURCE_FILES) and set(names) == SOURCE_FILES, "Export file set differs")
    data = {}
    for entry in entries:
        filename = entry["filename"]
        path = directory / filename
        require(path.is_file(), f"Missing required export: {filename}")
        with path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        require(digest == entry["sha256"], f"Hash mismatch: {filename}")
        with path.open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            require(bool(reader.fieldnames), f"Missing headers: {filename}")
            require(len(set(reader.fieldnames)) == len(reader.fieldnames), f"Duplicate headers: {filename}")
            records = list(reader)
        require(len(records) == entry["row_count"], f"Row count mismatch: {filename}")
        require(all(None not in row and None not in row.values() for row in records), f"Malformed CSV: {filename}")
        data[filename] = records
    checks = data["validation_results.csv"]
    require(bool(checks), "Validation export is empty")
    require(len({row["check_id"] for row in checks}) == len(checks), "Duplicate validation check")
    for row in checks:
        require(
            count(row["dataset_snapshot_id"]) == provenance["dataset_snapshot_id"]
            and count(row["validation_run_id"]) == provenance["validation_run_id"]
            and row["source_manifest_sha256"] == provenance["source_manifest_sha256"]
            and row["run_status"] == provenance["validation_status"]
            and row["check_status"] in {"Passed", "Warning"},
            "Validation export does not match manifest or contains a failed check",
        )
    source_rows = data["source_provenance.csv"]
    require(len(source_rows) == 6, "Expected six source-provenance rows")
    require(len({r["dataset_name"] for r in source_rows}) == 6, "Duplicate source dataset")
    for row in source_rows:
        require(
            count(row["dataset_snapshot_id"]) == provenance["dataset_snapshot_id"]
            and row["source_manifest_sha256"] == provenance["source_manifest_sha256"]
            and count(row["expected_row_count"]) == count(row["inserted_row_count"]),
            "Source provenance mismatch",
        )
    return manifest, data


def normalize_orders(rows: list[dict[str, str]]) -> list[dict]:
    ids = set()
    orders = []
    for row in rows:
        identifier = row["order_id"]
        require(bool(identifier.strip()) and identifier not in ids, "Missing or duplicate canonical order")
        ids.add(identifier)
        delivered = flag(row["is_delivered"])
        eligible = flag(row["is_delivery_eligible"])
        duration_eligible = flag(row["is_duration_eligible"])
        late = flag(row["is_late"]) if row["is_late"] else None
        duration = numeric(row["delivery_duration_hours"]) if row["delivery_duration_hours"] else None
        delay = count(row["days_late"]) if row["days_late"] else None
        score = count(row["selected_review_score"]) if row["selected_review_score"] else None
        status = row["order_status"].strip().lower() or "(Missing status)"
        require(delivered == (status == "delivered"), "Delivery status mismatch")
        require((not eligible or delivered) and eligible == (late is not None), "Delivery cohort mismatch")
        require(duration_eligible == (duration is not None), "Duration cohort mismatch")
        require((late is True and delay is not None and delay > 0) or (late is not True and delay is None), "Late severity mismatch")
        require(score is None or 1 <= score <= 5, "Invalid review score")
        orders.append({
            "month": month(row["purchase_month"]),
            "state": state(row["customer_state"]),
            "status": status,
            "delivered": delivered,
            "eligible": eligible,
            "late": late,
            "duration": duration,
            "delay": delay,
            "score": score,
        })
    return orders


def summarize(rows: list[dict]) -> dict:
    eligible = sum(row["eligible"] for row in rows)
    late = sum(row["late"] is True for row in rows)
    durations = [row["duration"] for row in rows if row["duration"] is not None]
    delays = [row["delay"] for row in rows if row["delay"] is not None]
    reviewed = [row["score"] for row in rows if row["score"] is not None]
    severe = sum(delay >= 14 for delay in delays)
    return {
        "source_order_count": len(rows),
        "delivered_order_count": sum(row["delivered"] for row in rows),
        "eligible_order_count": eligible,
        "on_time_order_count": eligible - late,
        "late_order_count": late,
        "late_rate": ratio(late, eligible),
        "duration_eligible_order_count": len(durations),
        "average_delivery_days": fmean(durations) / 24 if durations else None,
        "median_delivery_days": percentile(durations, .5) / 24 if durations else None,
        "p90_delivery_days": percentile(durations, .9) / 24 if durations else None,
        "severe_late_orders": severe,
        "severe_late_rate": ratio(severe, eligible),
        "average_days_late": fmean(delays) if delays else None,
        "reviewed_orders": len(reviewed),
        "one_star_reviews": reviewed.count(1),
        "one_star_rate": ratio(reviewed.count(1), len(reviewed)),
        "comparison_qualified": eligible >= MIN_GROUP,
    }


def groups(orders: list[dict], keys: tuple[str, ...]) -> list[dict]:
    buckets = defaultdict(list)
    for row in orders:
        buckets[tuple(row[key] for key in keys)].append(row)
    return [
        dict(zip(keys, values, strict=True)) | summarize(rows)
        for values, rows in sorted(buckets.items())
    ]


def reconcile_summary(rows: list[dict], expected: list[dict[str, str]], key: str) -> None:
    actual = {row[key]: row for row in rows if not row[key].startswith("(Missing")}
    other_key = {"month": "purchase_month", "state": "customer_state"}[key]
    convert = month if key == "month" else state
    sql = {convert(row[other_key]): row for row in expected}
    require(len(sql) == len(expected), "Duplicate SQL aggregate key")
    require(actual.keys() == sql.keys(), f"SQL {key} group mismatch")
    for name, row in actual.items():
        for field in COUNT_FIELDS:
            require(row[field] == count(sql[name][field]), f"SQL {key} count reconciliation failed")


def review_comparison(orders: list[dict], expected: list[dict[str, str]]) -> list[dict]:
    output = []
    sql = {(r["delivery_class"], count(r["review_score"])): r for r in expected}
    require(len(sql) == len(expected), "Duplicate SQL review group")
    require(set(key[0] for key in sql) <= {"Late", "On Time"}, "Unexpected SQL review class")
    for late, label in [(False, "On Time"), (True, "Late")]:
        rows = [row for row in orders if row["eligible"] and row["late"] is late]
        scores = Counter(row["score"] for row in rows)
        missing = scores.get(None, 0)
        usable = len(rows) - missing
        for score in range(1, 6):
            if rows:
                expected_row = sql.pop((label, score), None)
                require(expected_row is not None, "Missing SQL review score")
                require(count(expected_row["review_count"]) == scores.get(score, 0), "SQL review count mismatch")
                require(count(expected_row["orders_without_usable_review"]) == missing, "SQL missing-review mismatch")
        output.append({
            "delivery_class": label,
            "eligible_orders": len(rows),
            "usable_reviews": usable,
            "missing_reviews": missing,
            "score_counts": {str(score): scores.get(score, 0) for score in range(1, 6)},
            "one_star_rate": ratio(scores.get(1, 0), usable),
        })
    require(not sql, "Unmatched SQL review groups")
    return output


def categories(rows: list[dict[str, str]]) -> list[dict]:
    output = []
    names = set()
    for row in rows:
        name = row["product_category_name"]
        require(bool(name) and name not in names, "Duplicate or missing category label")
        names.add(name)
        metrics = {field: count(row[field]) for field in COUNT_FIELDS}
        require(
            metrics["late_order_count"] + metrics["on_time_order_count"] == metrics["eligible_order_count"]
            and metrics["eligible_order_count"] <= metrics["delivered_order_count"] <= metrics["source_order_count"]
            and metrics["duration_eligible_order_count"] <= metrics["source_order_count"],
            "Invalid category attribution counts",
        )
        output.append({
            "category": name, **metrics,
            "late_rate": ratio(metrics["late_order_count"], metrics["eligible_order_count"]),
            "comparison_qualified": metrics["eligible_order_count"] >= MIN_GROUP,
        })
    return sorted(output, key=lambda r: (-r["late_order_count"], r["category"]))


def seller_summary(rows: list[dict[str, str]]) -> dict:
    identifiers = set()
    qualified_late = []
    for row in rows:
        identifier = row["seller_id"]
        require(bool(identifier) and identifier not in identifiers, "Duplicate or missing seller")
        identifiers.add(identifier)
        metrics = {field: count(row[field]) for field in COUNT_FIELDS}
        require(
            metrics["late_order_count"] + metrics["on_time_order_count"] == metrics["eligible_order_count"]
            and metrics["eligible_order_count"] <= metrics["delivered_order_count"] <= metrics["source_order_count"]
            and metrics["duration_eligible_order_count"] <= metrics["source_order_count"],
            "Invalid seller attribution counts",
        )
        if metrics["eligible_order_count"] >= MIN_GROUP:
            qualified_late.append(metrics["late_order_count"])
    total = sum(qualified_late)
    top10 = sum(sorted(qualified_late, reverse=True)[:10])
    return {
        "seller_groups": len(rows),
        "qualified_sellers": len(qualified_late),
        "qualified_sellers_with_late_attributions": sum(v > 0 for v in qualified_late),
        "qualified_late_attributions": total,
        "top_10_late_attributions": top10,
        "top_10_late_attribution_share": ratio(top10, total),
        "grain": "distinct order-seller attributions; non-additive across sellers",
    }


def build(directory: Path) -> dict:
    manifest, data = load_exports(directory)
    orders = normalize_orders(data["order_delivery.csv"])
    require(bool(orders), "No canonical orders")
    months = groups(orders, ("month",))
    states = groups(orders, ("state",))
    reconcile_summary(months, data["monthly_delivery.csv"], "month")
    reconcile_summary(states, data["regional_delivery.csv"], "state")
    review = review_comparison(orders, data["review_delivery.csv"])
    total = summarize(orders)
    bands = []
    for label, lo, hi in [("1–3", 1, 3), ("4–7", 4, 7), ("8–13", 8, 13), ("14–30", 14, 30), ("31+", 31, None)]:
        number = sum(
            row["delay"] is not None and row["delay"] >= lo
            and (hi is None or row["delay"] <= hi)
            for row in orders
        )
        bands.append({"calendar_days_late": label, "orders": number, "share_of_late_orders": ratio(number, total["late_order_count"])})
    require(sum(b["orders"] for b in bands) == total["late_order_count"], "Severity reconciliation failed")
    by_month_state = groups(orders, ("month", "state"))
    require(sum(row["source_order_count"] for row in by_month_state) == len(orders), "Heatmap count mismatch")
    ranked = sorted(
        (row for row in states if row["comparison_qualified"] and not row["state"].startswith("(")),
        key=lambda row: (-row["late_order_count"], row["state"]),
    )
    top5 = sum(row["late_order_count"] for row in ranked[:5])
    provenance = manifest["provenance"]
    return {
        "schema_version": 1,
        "provenance": {
            "snapshot_id": provenance["dataset_snapshot_id"],
            "validation_run_id": provenance["validation_run_id"],
            "validation_status": provenance["validation_status"],
            "source_manifest_sha256": provenance["source_manifest_sha256"],
            "export_manifest_sha256": hashlib.sha256((directory / "manifest.json").read_bytes()).hexdigest(),
        },
        "definitions": {
            "minimum_eligible_comparison_group": MIN_GROUP,
            "severe_delay": "at least 14 calendar days after estimated date; analytical threshold, not contractual SLA",
            "rates": "fractions from 0 to 1; null for zero denominator",
            "duration": "separate duration-eligible cohort, continuous percentiles",
            "reviews": "one selected usable score per order; comparison is descriptive",
            "category_grain": "distinct order-category attribution, not additive across categories",
            "publication": "local aggregate review artifact; not automatically published",
        },
        "overview": total,
        "monthly": months,
        "states": states,
        "month_state": by_month_state,
        "delay_severity": bands,
        "review_comparison": review,
        "order_status": dict(sorted(Counter(r["status"] for r in orders).items())),
        "category_attribution": categories(data["category_delivery.csv"]),
        "seller_summary": seller_summary(data["seller_delivery.csv"]),
        "qualified_state_priorities": ranked[:10],
        "top_five_qualified_state_late_share": ratio(top5, total["late_order_count"]),
        "validation_checks": dict(sorted(Counter(r["check_status"] for r in data["validation_results.csv"]).items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-directory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        require(not args.output.exists(), "Output already exists; choose a new file")
        require(args.output.suffix.lower() == ".json", "Output must be a JSON file")
        result = build(args.export_directory)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        summary = result["overview"]
        print("Extended analysis built and checked.")
        print(f"Canonical orders: {summary['source_order_count']:,}")
        print(f"Eligible: {summary['eligible_order_count']:,}; late: {summary['late_order_count']:,}")
        print(f"Month groups: {len(result['monthly'])}; state groups: {len(result['states'])}")
        print(f"Month-state cells: {len(result['month_state'])}; category groups: {len(result['category_attribution'])}")
        print("Reconciled: monthly/state order counts, review distribution, delay severity, heatmap.")
        print(f"Local aggregate result: {args.output}")
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"Extended analysis stopped: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
