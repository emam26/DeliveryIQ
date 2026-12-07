"""Optional payment-method analysis on a separately verified seventh source.

This file is not silently folded into the original six-file snapshot. Its output
is private until the operator verifies the payment file came from the same
dataset release, reviews coverage, and approves publication.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from scripts.build_bi_snapshot import cents, integer, load, require

COLUMNS = {
    "order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value",
}
METHODS = {"credit_card", "boleto", "voucher", "debit_card", "not_defined"}


def analyze(payments_path, expected_sha256, export_directory):
    provenance, data = load(export_directory)
    digest = hashlib.sha256(payments_path.read_bytes()).hexdigest()
    require(digest == expected_sha256.lower(), "Payment source SHA-256 mismatch")
    orders = {r["order_id"]: r for r in data["commercial_order"]}
    require(len(orders) == len(data["commercial_order"]), "Duplicate order facts")
    keys = set()
    unmatched = 0
    order_amounts = Counter()
    method_counts = Counter()
    method_amounts = Counter()
    method_orders = defaultdict(set)
    installments = Counter()
    with payments_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames is not None and len(reader.fieldnames) == len(COLUMNS)
                and set(reader.fieldnames) == COLUMNS, "Invalid payment source headers")
        for row in reader:
            require(None not in row and None not in row.values(), "Malformed payment row")
            order_id = row["order_id"]
            sequential = integer(row["payment_sequential"])
            require(bool(order_id.strip()) and sequential > 0, "Invalid payment identity")
            key = (order_id, sequential)
            require(key not in keys, "Duplicate payment key")
            keys.add(key)
            method = row["payment_type"].strip().lower()
            require(method in METHODS, "Unknown payment method")
            value = cents(row["payment_value"])
            installment_count = integer(row["payment_installments"])
            if order_id not in orders:
                unmatched += 1
                continue
            order_amounts[order_id] += value
            method_counts[method] += 1
            method_amounts[method] += value
            method_orders[method].add(order_id)
            if method == "credit_card":
                installments[installment_count] += 1
    require(bool(keys), "Empty payment source")
    eligible = {k for k, r in orders.items() if not r["commercial_exclusion"]}
    with_payment = eligible.intersection(order_amounts)
    differences = [
        order_amounts[k] - cents(orders[k]["merchandise_value"]) - cents(orders[k]["freight_value"])
        for k in with_payment
    ]
    return {
        "status": "private_review_candidate",
        "provenance": {
            "payment_source_sha256": digest,
            "six_file_snapshot_id": provenance["dataset_snapshot_id"],
            "six_file_manifest_sha256": provenance["source_manifest_sha256"],
            "validation_run_id": provenance["validation_run_id"],
        },
        "source_payment_records": len(keys),
        "matched_payment_records": len(keys) - unmatched,
        "unmatched_payment_records": unmatched,
        "matched_orders": len(order_amounts),
        "orders_without_payment_records": len(orders) - len(order_amounts),
        "matched_payment_value_brl": sum(method_amounts.values()) / 100,
        "methods": [
            {"method": method, "records": method_counts[method],
             "attributed_orders": len(method_orders[method]),
             "payment_value_brl": method_amounts[method] / 100}
            for method in sorted(method_counts)
        ],
        "credit_card_installments": [
            {"installments": i, "payment_records": n} for i, n in sorted(installments.items())
        ],
        "commercial_order_comparison": {
            "commercial_orders": len(eligible),
            "with_payment_records": len(with_payment),
            "without_payment_records": len(eligible) - len(with_payment),
            "exact_item_plus_freight_matches": differences.count(0),
            "nonzero_differences": sum(d != 0 for d in differences),
            "signed_difference_brl": sum(differences) / 100,
            "absolute_difference_brl": sum(map(abs, differences)) / 100,
        },
        "limitations": [
            "Payment records are not cash settlement, profit, net revenue or refunds.",
            "An order can use multiple methods; attributed order counts are non-additive.",
            "Installment distribution is by credit-card payment record, not customer.",
            "The seventh file has independent provenance; shared release identity needs review.",
            "Differences are descriptive and are not automatically classified as errors.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payments", type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="Previously verified payment CSV hash")
    parser.add_argument("--export", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    require(not args.output.resolve().is_relative_to(root / "site"), "Private output only")
    result = analyze(args.payments, args.sha256, args.export)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("Payment analysis written as a private review candidate.")


if __name__ == "__main__":
    main()
