"""Reconcile private BI CSVs and build an aggregate-only public snapshot candidate.

No SQL or third-party libraries required. This never writes into site/. A human
must review the candidate and dataset redistribution terms before publication.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import median

from scripts.bi_forecast import forecast, month_number

FILES = {
    "commercial_order", "commercial_item", "commercial_growth", "commercial_category",
    "commercial_state", "customer_cohort", "customer_segments", "customer_repeat",
    "category_pareto", "delivery_stages", "stage_summary", "stage_exclusions",
    "order_demand", "bi_checks",
}
CHECKS = {
    "order_grain", "order_population", "category_merchandise", "category_freight",
    "commercial_eligibility", "cohort_bounds", "stage_population",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(raw):
    value = int(raw)
    require(value >= 0, "Negative count")
    return value


def cents(raw):
    amount = Decimal(raw)
    require(amount.is_finite() and amount >= 0 and amount * 100 == int(amount * 100),
            "Invalid monetary value")
    return int(amount * 100)


def bit(raw):
    value = raw.strip().lower()
    require(value in {"1", "0", "true", "false"}, "Invalid bit")
    return value in {"1", "true"}


def month(raw):
    if not raw:
        return ""
    value = date.fromisoformat(raw)
    require(value.day == 1, "Invalid purchase month")
    return value.strftime("%Y-%m")


def amount(value):
    return value / 100


def ratio(n, d):
    return n / d if d else None


def check_derived(raw, expected, label):
    """Reconcile SQL six-decimal results, including null denominator semantics."""
    if expected is None:
        require(raw == "", label + " must be null")
        return
    require(raw != "", label + " is missing")
    actual = Decimal(raw)
    # Allow half a final decimal unit plus intermediate SQL division rounding.
    require(actual.is_finite() and abs(actual - expected) <= Decimal("0.00000051"),
            label + " mismatch")


def decimal_ratio(n, d):
    return Decimal(n) / Decimal(d) if d else None


def public_cohort_active(size, active, offset):
    """Suppress nonzero small active or complementary counts after M0.

    True zero and full retention remain visible. None means an observed cell
    was withheld, not a missing month. This is not an anonymization guarantee.
    """
    require(size > 0 and 0 <= active <= size and offset >= 0 and
            (offset != 0 or active == size), "Invalid cohort count")
    if offset > 0 and (0 < active < 30 or 0 < size - active < 30):
        return None
    return active


def load(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    entries = manifest["files"]
    names = [row["filename"] for row in entries]
    require(len(names) == len(FILES) and set(names) == {x + ".csv" for x in FILES},
            "Unexpected BI export file set")
    provenance = manifest["provenance"]
    require(provenance["validation_status"] in {"Passed", "Warning"},
            "Snapshot not validated")
    data = {}
    for entry in entries:
        name = entry["filename"]
        path = directory / name
        require(hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"],
                "Export hash mismatch: " + name)
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            require(bool(reader.fieldnames) and len(set(reader.fieldnames)) == len(reader.fieldnames),
                    "Missing or duplicate headers: " + name)
            rows = list(reader)
        require(len(rows) == entry["row_count"] and
                all(None not in row and None not in row.values() for row in rows),
                "Malformed export or row count mismatch: " + name)
        data[name[:-4]] = rows
    checks = data["bi_checks"]
    require(len(checks) == len(CHECKS) and {r["check_id"] for r in checks} == CHECKS
            and all(Decimal(r["difference"]) == 0 for r in checks),
            "SQL BI checks failed")
    return provenance, data


def unique(rows, key, label):
    result = {}
    for row in rows:
        k = key(row)
        require(k not in result, "Duplicate " + label)
        result[k] = row
    return result


def build(directory, snapshot):
    provenance, data = load(directory)
    base = snapshot["snapshot"]
    require(provenance["dataset_snapshot_id"] == base["id"] and
            provenance["source_manifest_sha256"] == base["manifestSha256"] and
            type(provenance["validation_run_id"]) is int and provenance["validation_run_id"] > 0,
            "BI export does not match the published delivery snapshot")
    orders = unique(data["commercial_order"], lambda r: r["order_id"], "order")
    require(all(orders), "Blank order identity")
    flags = {}
    sales = {}
    monthly_counts = Counter()
    excluded = Counter()
    customer_orders = defaultdict(list)
    by_month = defaultdict(lambda: [0, 0, 0])
    by_state = defaultdict(lambda: [0, 0, 0, 0, 0])
    all_dates = []
    for order_id, row in orders.items():
        m = month(row["purchase_month"])
        purchased = row["order_purchase_timestamp"]
        if purchased:
            dt = date.fromisoformat(purchased[:10])
            require(dt.strftime("%Y-%m") == m, "Purchase timestamp/month mismatch")
            all_dates.append(dt)
        else:
            require(not m, "Missing purchase timestamp")
        delivered = bit(row["is_delivered"])
        eligible = bit(row["is_delivery_eligible"])
        late = bit(row["is_late"]) if row["is_late"] else None
        require(eligible == (late is not None) and (not eligible or delivered),
                "Delivery classification mismatch")
        flags[order_id] = (delivered, eligible, late, m, row["customer_state"])
        monthly_counts[m] += 1
        if row["commercial_exclusion"]:
            require(not row["merchandise_value"] and not row["freight_value"],
                    "Excluded order has commercial amounts")
            excluded[row["commercial_exclusion"]] += 1
            continue
        require(delivered and m and integer(row["item_count"]) > 0,
                "Invalid commercial order")
        price, freight = cents(row["merchandise_value"]), cents(row["freight_value"])
        sales[order_id] = (price, freight)
        acc = by_month[m]
        acc[0] += 1
        acc[1] += price
        acc[2] += freight
        acc = by_state[m, row["customer_state"]]
        for i, value in enumerate((1, price, freight, int(eligible), int(late is True))):
            acc[i] += value
        if row["customer_unique_id"].strip():
            customer_orders[row["customer_unique_id"]].append((dt, price))
    base_counts = snapshot["orders"]
    require(len(orders) == base_counts["all"] and
            sum(f[0] for f in flags.values()) == base_counts["delivered"] and
            sum(f[1] for f in flags.values()) == base_counts["eligible"] and
            sum(f[2] is True for f in flags.values()) == base_counts["late"],
            "BI order population differs from published baseline")

    # Reconcile item totals before grouping. Never multiply order-level amounts by items.
    items = unique(data["commercial_item"],
                   lambda r: (r["order_id"], r["order_item_id"]), "item")
    item_sums = defaultdict(lambda: [0, 0, 0])
    category_sums = defaultdict(lambda: [0, 0, 0, set()])
    for (order_id, _), row in items.items():
        if order_id not in sales:
            continue
        require(bit(row["is_valid"]), "Eligible order contains an invalid item")
        price, freight = cents(row["price"]), cents(row["freight_value"])
        acc = item_sums[order_id]
        acc[0] += price
        acc[1] += freight
        acc[2] += 1
        acc = category_sums[flags[order_id][3], row["category"]]
        acc[0] += price
        acc[1] += freight
        acc[2] += 1
        acc[3].add(order_id)
    for order_id, (price, freight) in sales.items():
        require(item_sums[order_id] == [price, freight, integer(orders[order_id]["item_count"])],
                "Order/item reconciliation failed")

    # Match SQL summaries against independent Python calculations.
    sql_month = unique(data["commercial_growth"], lambda r: month(r["purchase_month"]), "SQL month")
    require(set(sql_month) == set(monthly_counts) - {""}, "Monthly coverage mismatch")
    monthly = []
    previous_month = None
    previous_price = None
    for m in sorted(sql_month):
        row = sql_month[m]
        count, price, freight = by_month[m]
        require(integer(row["all_orders"]) == monthly_counts[m] and
                integer(row["commercial_orders"]) == count and
                integer(row["excluded_orders"]) == monthly_counts[m] - count,
                "Monthly order count mismatch")
        if count:
            require((cents(row["merchandise_value_brl"]), cents(row["freight_value_brl"]),
                     cents(row["gross_order_value_brl"])) == (price, freight, price + freight),
                    "Monthly money mismatch")
        else:
            require(not any(row[k] for k in ("merchandise_value_brl", "freight_value_brl",
                                            "gross_order_value_brl")), "Empty month has amounts")
        check_derived(row["merchandise_aov_brl"],
                      decimal_ratio(price, count * 100), "Monthly AOV")
        check_derived(row["freight_to_merchandise"],
                      decimal_ratio(freight, price), "Monthly freight ratio")
        growth = (decimal_ratio(price - previous_price, previous_price)
                  if count and previous_price is not None and previous_month is not None
                  and month_number(m) - month_number(previous_month) == 1 else None)
        check_derived(row["mom_merchandise_growth"], growth, "Monthly MoM growth")
        previous_month, previous_price = m, price if count else None
        monthly.append({"month": m, "orders": count, "all_orders": monthly_counts[m],
                        "merchandise": amount(price) if count else None,
                        "freight": amount(freight) if count else None})
    sql_cat = unique(data["commercial_category"],
                     lambda r: (month(r["purchase_month"]), r["category"]), "SQL category")
    require(set(sql_cat) == set(category_sums), "Category coverage mismatch")
    categories = []
    for (m, category), (price, freight, count, ids) in sorted(category_sums.items()):
        row = sql_cat[m, category]
        require((cents(row["merchandise_value_brl"]), cents(row["freight_value_brl"]),
                 integer(row["item_count"]), integer(row["attributed_orders"])) ==
                (price, freight, count, len(ids)), "Category reconciliation failed")
        categories.append({"month": m, "category": category, "merchandise": amount(price),
                           "freight": amount(freight), "items": count})
    sql_state = unique(data["commercial_state"],
                       lambda r: (month(r["purchase_month"]), r["customer_state"]), "SQL state")
    require(set(sql_state) == set(by_state), "State coverage mismatch")
    regions = []
    for (m, state), (count, price, freight, eligible, late) in sorted(by_state.items()):
        row = sql_state[m, state]
        require((integer(row["commercial_orders"]), cents(row["merchandise_value_brl"]),
                 cents(row["freight_value_brl"]), integer(row["delivery_eligible_orders"]),
                 integer(row["late_orders"])) == (count, price, freight, eligible, late),
                "State reconciliation failed")
        regions.append({"month": m, "state": state or "(Missing state)", "orders": count,
                        "merchandise": amount(price), "freight": amount(freight),
                        "eligible": eligible, "late": late})
    pareto_totals = defaultdict(lambda: [0, 0, 0])
    for (_, cat), (price, freight, count, _) in category_sums.items():
        for i, value in enumerate((price, freight, count)):
            pareto_totals[cat][i] += value
    sql_pareto = unique(data["category_pareto"], lambda r: r["category"], "SQL Pareto")
    require(set(sql_pareto) == set(pareto_totals), "Pareto category coverage mismatch")
    total_price = sum(p[0] for p in pareto_totals.values())
    for cat, (price, freight, count) in pareto_totals.items():
        row = sql_pareto[cat]
        require((cents(row["merchandise_value_brl"]), cents(row["freight_value_brl"]),
                 integer(row["item_count"])) == (price, freight, count), "Pareto totals mismatch")
        cumulative = sum(p[0] for p in pareto_totals.values() if p[0] >= price)
        check_derived(row["value_share"], decimal_ratio(price, total_price), "Pareto value share")
        check_derived(row["cumulative_value_share"], decimal_ratio(cumulative, total_price),
                      "Pareto cumulative share")

    # Demand volume is placed orders, including orders subsequently cancelled.
    observed = sorted(m for m in monthly_counts if m)
    demand = unique(data["order_demand"], lambda r: month(r["purchase_month"]), "demand month")
    require(set(demand) == set(observed), "Demand month coverage mismatch")
    complete = observed[1:-1]
    for m, row in demand.items():
        require(integer(row["orders_placed"]) == monthly_counts[m] and
                bit(row["interior_month"]) == (m in complete), "Demand reconciliation failed")
    demand_rows = [{"month": m, "orders": monthly_counts[m]} for m in complete]
    try:
        demand_forecast = forecast(demand_rows)
    except ValueError:
        demand_forecast = {"status": "non_contiguous_history", "observations": len(demand_rows)}

    # First observed purchase is not necessarily lifetime acquisition.
    cohorts = defaultdict(set)
    active = defaultdict(set)
    for identifier, purchases in customer_orders.items():
        periods = sorted({dt.strftime("%Y-%m") for dt, _ in purchases})
        first = periods[0]
        cohorts[first].add(identifier)
        for m in periods:
            active[first, m].add(identifier)
    expected_cohorts = {}
    for first in sorted(set(cohorts) & set(complete)):
        for m in complete:
            if m >= first:
                offset = month_number(m) - month_number(first)
                expected_cohorts[first, offset] = (len(cohorts[first]), len(active[first, m]))
    sql_cohorts = unique(data["customer_cohort"],
                         lambda r: (month(r["cohort_month"]), integer(r["month_offset"])),
                         "SQL cohort")
    require(set(sql_cohorts) == set(expected_cohorts), "Cohort coverage mismatch")
    cohort_rows = []
    for (first, offset), (size, count) in sorted(expected_cohorts.items()):
        row = sql_cohorts[first, offset]
        require((integer(row["cohort_size"]), integer(row["active_customers"])) == (size, count),
                "Cohort reconciliation failed")
        if size >= 30:
            cohort_rows.append({"month": first, "offset": offset, "size": size,
                                "active": public_cohort_active(size, count, offset)})

    # Fixed 90-day recency, repeat frequency and population median monetary value.
    repeat = sum(len(p) >= 2 for p in customer_orders.values())
    sql_repeat = data["customer_repeat"]
    require(len(sql_repeat) == int(bool(customer_orders)), "Repeat summary coverage mismatch")
    if sql_repeat:
        require(integer(sql_repeat[0]["identified_customers"]) == len(customer_orders) and
                integer(sql_repeat[0]["repeat_customers"]) == repeat, "Repeat reconciliation failed")
    as_of = max(all_dates) if all_dates else None
    totals = {k: sum(price for _, price in p) for k, p in customer_orders.items()}
    cutoff = median(totals.values()) if totals else None
    segment_totals = defaultdict(lambda: [0, 0, 0])
    for identifier, purchases in customer_orders.items():
        recency = (as_of - max(dt for dt, _ in purchases)).days
        frequency = len(purchases)
        label = ("Active repeat" if recency <= 90 else "Lapsed repeat") if frequency >= 2 else (
            "Recent single purchase" if recency <= 90 else "Older single purchase")
        band = "Higher value" if totals[identifier] >= cutoff else "Lower value"
        acc = segment_totals[label, band]
        acc[0] += 1
        acc[1] += frequency
        acc[2] += totals[identifier]
    sql_segments = unique(data["customer_segments"],
                          lambda r: (r["segment"], r["value_band"]), "SQL RFM segment")
    require(set(sql_segments) == set(segment_totals), "RFM coverage mismatch")
    segments = []
    for (label, band), (count, frequency, price) in sorted(segment_totals.items()):
        row = sql_segments[label, band]
        require(row["as_of_date"] == as_of.isoformat() and
                (integer(row["customers"]), integer(row["orders"]),
                 cents(row["merchandise_value_brl"])) == (count, frequency, price),
                "RFM reconciliation failed")
        segments.append({"segment": label, "band": band, "customers": count,
                         "orders": frequency, "merchandise": amount(price)})

    # Stage durations use a separate complete, monotonic timestamp cohort.
    stages = unique(data["delivery_stages"], lambda r: r["order_id"], "stage order")
    require(set(stages) == set(orders), "Stage order coverage mismatch")
    stage_groups = defaultdict(lambda: [0, 0, Decimal(0), Decimal(0), Decimal(0)])
    stage_reasons = Counter()
    hours = ("approval_hours", "dispatch_hours", "transit_hours")
    for order_id, row in stages.items():
        _, eligible, late, m, state = flags[order_id]
        require(month(row["purchase_month"]) == m and row["customer_state"] == state and
                bit(row["is_delivery_eligible"]) == eligible and
                (bit(row["is_late"]) if row["is_late"] else None) == late,
                "Stage cohort mismatch")
        label = "Unclassified" if not eligible else ("Late" if late else "On time")
        acc = stage_groups[m, label]
        acc[0] += 1
        reason = row["stage_exclusion"]
        stage_reasons[reason] += 1
        if reason:
            require(not any(row[k] for k in hours), "Excluded stage has hours")
            continue
        durations = [Decimal(row[k]) for k in hours]
        require(all(v.is_finite() and v >= 0 for v in durations), "Invalid stage duration")
        acc[1] += 1
        for i, value in enumerate(durations):
            acc[i + 2] += value
    sql_stages = unique(data["stage_summary"],
                        lambda r: (month(r["purchase_month"]), r["delivery_class"]), "SQL stage")
    require(set(sql_stages) == set(stage_groups), "Stage summary coverage mismatch")
    stage_rows = []
    for (m, label), (total, eligible, *values) in sorted(stage_groups.items()):
        row = sql_stages[m, label]
        require((integer(row["all_orders"]), integer(row["stage_eligible_orders"]),
                 integer(row["stage_excluded_orders"])) == (total, eligible, total - eligible),
                "Stage count mismatch")
        for key, value in zip(hours, values, strict=True):
            raw = row["mean_" + key]
            require((eligible == 0 and not raw) or (eligible > 0 and
                    abs(Decimal(raw) - value / eligible) < Decimal("0.001")),
                    "Stage mean mismatch")
        stage_rows.append({"month": m, "class": label, "all": total, "eligible": eligible,
                           **{k: float(v) for k, v in zip(hours, values, strict=True)}})
    require({r["stage_exclusion"]: integer(r["orders"]) for r in data["stage_exclusions"]}
            == dict(stage_reasons), "Stage exclusion mismatch")

    return {
        "schemaVersion": 1,
        "provenance": {"snapshotId": base["id"], "manifestSha256": base["manifestSha256"],
                       "validationRun": provenance["validation_run_id"],
                       "validationStatus": provenance["validation_status"],
                       "biChecks": len(CHECKS), "reconciliation": "passed"},
        "overview": {"orders": len(sales), "excluded": len(orders) - len(sales),
                     "merchandise": amount(sum(p for p, _ in sales.values())),
                     "freight": amount(sum(f for _, f in sales.values())),
                     "customers": len(customer_orders), "repeat": repeat,
                     "asOf": as_of.isoformat() if as_of else None,
                     "missingCustomerOrders": len(sales) - sum(map(len, customer_orders.values())),
                     "missingPurchaseMonth": monthly_counts[""]},
        "exclusions": dict(excluded),
        "monthly": monthly, "categories": categories, "regions": regions,
        "cohorts": cohort_rows, "segments": segments,
        "stages": stage_rows, "stageExclusions": dict(stage_reasons),
        "forecast": demand_forecast,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, default=Path("site/data/snapshot.json"))
    parser.add_argument("--raw-reconciliation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    site = Path(__file__).resolve().parents[1] / "site"
    require(not args.output.resolve().is_relative_to(site), "Never write a candidate into site/")
    require(not args.output.exists(), "Output already exists")
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    b = build(args.export, snapshot)
    raw = json.loads(args.raw_reconciliation.read_text(encoding="utf-8"))
    r = raw["reconciliation"]
    provenance = json.loads((args.export / "manifest.json").read_text(encoding="utf-8"))["provenance"]
    require(raw["provenance"] == provenance and
            raw["bi_export_manifest_sha256"] ==
                hashlib.sha256((args.export / "manifest.json").read_bytes()).hexdigest() and
            r["status"] == "Passed" and r["canonical_orders"] == snapshot["orders"]["all"] and
            r["commercial_orders"] == b["overview"]["orders"] and
            r["excluded_orders"] == b["overview"]["excluded"] and
            r["merchandise_cents"] == round(b["overview"]["merchandise"]*100) and
            r["freight_cents"] == round(b["overview"]["freight"]*100),
            "Raw reconciliation evidence is missing, stale, or inconsistent")
    b["provenance"]["rawOrdersReconciled"] = r["canonical_orders"]
    snapshot["bi"] = b
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(snapshot, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")
    print("Aggregate candidate reconciled; manual publication review is still required.")


if __name__ == "__main__":
    main()
