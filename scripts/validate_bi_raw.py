"""Independent raw-source commercial reconciliation.

The existing baseline export provides the six source hashes. Compare every
canonical order's commercial eligibility and exact cent amounts with the BI
export. Raw data stays local; the report contains no order/customer identifiers.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from decimal import InvalidOperation
from pathlib import Path

from scripts.build_bi_snapshot import cents, integer, load, require, unique
from scripts.build_extended_analysis import load_exports

SOURCES = {
    "olist_orders_dataset.csv", "olist_order_items_dataset.csv",
    "olist_customers_dataset.csv", "olist_sellers_dataset.csv",
    "olist_products_dataset.csv", "olist_order_reviews_dataset.csv",
}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames is not None and
                len(set(reader.fieldnames)) == len(reader.fieldnames), "Malformed source headers")
        rows = list(reader)
    require(all(None not in row and None not in row.values() for row in rows),
            "Malformed source rows")
    return rows


def typed_id(raw):
    try:
        value = int(raw)
        return value if -2147483648 <= value <= 2147483647 else None
    except ValueError:
        return None


def parse_purchase(raw):
    try:
        result = datetime.fromisoformat(raw)
        return result if result.tzinfo is None else None
    except ValueError:
        return None


def raw_reconcile(orders, items, customers, commercial_rows):
    # Ambiguous identities must be resolved explicitly, never silently deduplicated.
    canonical = unique(orders, lambda r: r["order_id"], "raw order key")
    customer_lookup = unique(customers, lambda r: r["customer_id"], "raw customer key")
    require(all(k.strip() and k == k.strip() for k in canonical),
            "Blank or whitespace-padded raw order key")
    require(all(k.strip() and k == k.strip() for k in customer_lookup),
            "Blank or whitespace-padded raw customer key")
    orphan_orders = sum(r["customer_id"] not in customer_lookup for r in orders)
    orphan_items = sum(r["order_id"] not in canonical for r in items)
    require(orphan_orders == 0, f"Orphan order/customer references: {orphan_orders}")
    require(orphan_items == 0, f"Orphan item/order references: {orphan_items}")
    expected = unique(commercial_rows, lambda r: r["order_id"], "BI order")
    require(set(canonical) == set(expected), "Raw canonical order set mismatch")
    by_order = defaultdict(lambda: defaultdict(list))
    for row in items:
        by_order[row["order_id"]][typed_id(row["order_item_id"])].append(row)
    valid_count = excluded_count = merchandise = freight = 0
    for key, row in canonical.items():
        result = expected[key]
        typed_items = by_order[key]
        require(integer(result["item_count"]) == len(typed_items), "Raw item count mismatch")
        purchased = parse_purchase(row["order_purchase_timestamp"])
        invalid = False
        price = shipping = 0
        for item_key, group in typed_items.items():
            if item_key is None or item_key <= 0 or len(group) != 1:
                invalid = True
                continue
            try:
                price += cents(group[0]["price"])
                shipping += cents(group[0]["freight_value"])
            except (InvalidOperation, ValueError, OverflowError):
                invalid = True
        if row["order_status"].strip().lower() != "delivered":
            reason = "not_delivered"
        elif purchased is None:
            reason = "invalid_purchase_date"
        elif not typed_items:
            reason = "missing_items"
        elif invalid:
            reason = "invalid_or_duplicate_items"
        else:
            reason = ""
        require(result["commercial_exclusion"] == reason, "Raw commercial eligibility mismatch")
        customer = customer_lookup.get(row["customer_id"], {})
        require(result["customer_unique_id"] == customer.get("customer_unique_id", "") and
                result["customer_state"] == customer.get("customer_state", ""),
                "Raw customer attribution mismatch")
        if reason:
            require(not result["merchandise_value"] and not result["freight_value"],
                    "Excluded BI order has money")
            excluded_count += 1
        else:
            require(cents(result["merchandise_value"]) == price and
                    cents(result["freight_value"]) == shipping, "Raw order money mismatch")
            merchandise += price
            freight += shipping
            valid_count += 1
    return {
        "canonical_orders": len(canonical), "commercial_orders": valid_count,
        "excluded_orders": excluded_count, "merchandise_cents": merchandise,
        "freight_cents": freight, "status": "Passed",
    }


def validate(raw_directory, baseline_directory, bi_directory):
    manifest, baseline = load_exports(baseline_directory)
    provenance, bi = load(bi_directory)
    old = manifest["provenance"]
    require(old["dataset_snapshot_id"] == provenance["dataset_snapshot_id"] and
            old["source_manifest_sha256"] == provenance["source_manifest_sha256"],
            "Baseline and BI source identity differ")
    source_rows = baseline["source_provenance.csv"]
    sources = unique(source_rows, lambda r: r["source_filename"], "source manifest filename")
    hashes = {name: r["source_sha256"] for name, r in sources.items()}
    require(set(hashes) == SOURCES, "Unexpected six-file source inventory")
    for name, digest in hashes.items():
        with (raw_directory / name).open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == digest,
                    "Raw source hash mismatch: " + name)
    result = raw_reconcile(
        read(raw_directory / "olist_orders_dataset.csv"),
        read(raw_directory / "olist_order_items_dataset.csv"),
        read(raw_directory / "olist_customers_dataset.csv"),
        bi["commercial_order"],
    )
    return {
        "provenance": provenance,
        "bi_export_manifest_sha256": hashlib.sha256((bi_directory/"manifest.json").read_bytes()).hexdigest(),
        "source_hashes": hashes,
        "reconciliation": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-directory", type=Path, required=True)
    parser.add_argument("--baseline-export", type=Path, required=True)
    parser.add_argument("--bi-export", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.resolve().is_relative_to(Path(__file__).resolve().parents[1]/"site"),
            "Raw reconciliation report is local only")
    result = validate(args.raw_directory, args.baseline_export, args.bi_export)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("Raw-to-BI order eligibility and exact-cent reconciliation passed.")


if __name__ == "__main__":
    main()
