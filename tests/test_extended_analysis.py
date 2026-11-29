"""Offline tests for the aggregate extension; data are synthetic fixtures."""

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_extended_analysis import (
    build,
    COUNT_FIELDS,
    month,
    normalize_orders,
    percentile,
    ratio,
    summarize,
)


def order(identifier, st, m, delivered, eligible, late, duration, delay, score):
    return {
        "order_id": identifier,
        "customer_state": st,
        "purchase_month": m,
        "order_status": "delivered" if delivered else "canceled",
        "is_delivered": str(delivered),
        "is_delivery_eligible": str(eligible),
        "is_late": "" if late is None else str(late),
        "is_duration_eligible": str(duration is not None),
        "delivery_duration_hours": "" if duration is None else str(duration),
        "days_late": "" if delay is None else str(delay),
        "selected_review_score": "" if score is None else str(score),
    }


class ExtendedAnalysisTests(unittest.TestCase):
    def test_null_denominators_and_continuous_percentile(self):
        self.assertIsNone(ratio(0, 0))
        self.assertIsNone(percentile([], 0.9))
        self.assertAlmostEqual(percentile([0, 100], 0.9), 90)
        self.assertIsNone(summarize([])["late_rate"])
        self.assertEqual(month(""), "(Missing month)")

    def test_invalid_cohort_and_duplicate_are_rejected(self):
        sample = order("id-1", "SP", "2018-01-01", True, True, False, 24, None, 5)
        with self.assertRaises(ValueError):
            normalize_orders([sample, sample])
        with self.assertRaises(ValueError):
            normalize_orders([sample | {"is_late": "", "is_delivery_eligible": "True"}])

    def test_manifest_bound_build(self):
        manifest_hash = "a" * 64
        ctx = {"dataset_snapshot_id": 1, "validation_run_id": 1, "validation_status": "Warning", "source_manifest_sha256": manifest_hash}
        raw = [
            order("order-001", "SP", "2018-01-01", True, True, False, 24, None, 5),
            order("order-002", "SP", "2018-01-01", True, True, True, 480, 14, 1),
            order("order-003", "RJ", "2018-02-01", False, False, None, None, None, None),
            order("order-004", "RJ", "2018-02-01", True, False, None, 48, None, 4),
        ]
        summary = lambda rows: {k: summarize(normalize_orders(rows))[k] for k in COUNT_FIELDS}
        all_counts = summary(raw)
        fixtures = {
            "order_delivery.csv": raw,
            "monthly_delivery.csv": [
                {"purchase_month": "2018-01-01", **summary(raw[:2])},
                {"purchase_month": "2018-02-01", **summary(raw[2:])},
            ],
            "regional_delivery.csv": [
                {"customer_state": "SP", **summary(raw[:2])},
                {"customer_state": "RJ", **summary(raw[2:])},
            ],
            "category_delivery.csv": [{"product_category_name": "example", **all_counts}],
            "seller_delivery.csv": [{"seller_id": "private-seller-id", **all_counts}],
            "review_delivery.csv": [
                {"delivery_class": label, "review_score": score, "review_count": int(score == actual), "orders_without_usable_review": 0}
                for label, actual in [("On Time", 5), ("Late", 1)] for score in range(1, 6)
            ],
            "source_provenance.csv": [
                {"dataset_snapshot_id": 1, "source_manifest_sha256": manifest_hash, "dataset_name": name, "expected_row_count": n, "inserted_row_count": n}
                for name, n in [("orders", 4), ("customers", 4), ("sellers", 1), ("items", 4), ("products", 1), ("reviews", 3)]
            ],
            "validation_results.csv": [
                {"dataset_snapshot_id": 1, "validation_run_id": 1, "source_manifest_sha256": manifest_hash, "run_status": "Warning", "check_id": "test", "check_status": "Warning"}
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            entries = []
            for name, rows in fixtures.items():
                target = directory / name
                with target.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
                entries.append({"filename": name, "row_count": len(rows), "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
            (directory / "manifest.json").write_text(json.dumps({"provenance": ctx, "files": entries}))
            result = build(directory)
            self.assertEqual(result["overview"]["source_order_count"], 4)
            self.assertEqual(result["overview"]["duration_eligible_order_count"], 3)
            self.assertEqual(result["overview"]["late_rate"], 0.5)
            self.assertEqual(result["overview"]["severe_late_orders"], 1)
            self.assertEqual(result["delay_severity"][3]["orders"], 1)
            self.assertIsNone(result["monthly"][1]["late_rate"])
            self.assertEqual(result["review_comparison"][1]["score_counts"]["1"], 1)
            self.assertEqual(result["seller_summary"]["qualified_sellers"], 0)
            public_candidate = json.dumps(result)
            self.assertNotIn("order-001", public_candidate)
            self.assertNotIn("private-seller-id", public_candidate)
            with (directory / "monthly_delivery.csv").open("a") as stream:
                stream.write("\n")
            with self.assertRaisesRegex(ValueError, "Hash mismatch"):
                build(directory)


if __name__ == "__main__":
    unittest.main()
