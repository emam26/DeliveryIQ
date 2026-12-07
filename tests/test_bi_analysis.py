"""Synthetic test fixtures only. No claim about observed Olist values."""

from __future__ import annotations

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.bi_forecast import forecast, next_month
from scripts.build_bi_snapshot import CHECKS, build, public_cohort_active
from scripts.payment_analysis import analyze
from scripts.validate_bi_raw import raw_reconcile
from scripts.build_executive_report import report


def fixture():
    def order(key, customer, day, price, freight, reason="", late=False, items=1):
        delivered = reason != "not_delivered"
        return {
            "order_id": key, "customer_unique_id": customer, "customer_state": "SP",
            "purchase_month": day[:7] + "-01", "order_purchase_timestamp": day + " 12:00:00",
            "is_delivered": str(delivered), "is_delivery_eligible": str(delivered),
            "is_late": str(late) if delivered else "", "item_count": items,
            "commercial_exclusion": reason, "merchandise_value": price, "freight_value": freight,
        }

    orders = [
        order("private-a", "customer-a", "2018-01-01", "100.00", "10.00", items=2),
        order("private-b", "customer-b", "2018-02-10", "30.00", "5.00", late=True),
        order("private-c", "customer-b", "2018-03-10", "40.00", "6.00"),
        order("private-d", "customer-c", "2018-02-20", "20.00", "4.00"),
        order("private-e", "customer-d", "2018-04-15", "", "", "not_delivered", items=0),
        order("private-f", "customer-e", "2018-03-13", "", "", "invalid_or_duplicate_items"),
        order("private-g", "", "2018-03-15", "50.00", "5.00"),
    ]
    items = [
        {"order_id": key, "order_item_id": idx, "category": cat,
         "price": price, "freight_value": freight, "is_valid": valid,
         "product_id": "private-product", "seller_id": "private-seller"}
        for key, idx, cat, price, freight, valid in [
            ("private-a", 1, "A", 60, 6, 1), ("private-a", 2, "B", 40, 4, 1),
            ("private-b", 1, "A", 30, 5, 1), ("private-c", 1, "B", 40, 6, 1),
            ("private-d", 1, "A", 20, 4, 1), ("private-g", 1, "B", 50, 5, 1),
            ("private-f", 1, "B", "", "", 0),
        ]
    ]
    growth = [
        {"purchase_month": m, "all_orders": total, "commercial_orders": count,
         "excluded_orders": total-count, "merchandise_value_brl": price,
         "freight_value_brl": freight, "gross_order_value_brl": gross,
         "merchandise_aov_brl": aov, "freight_to_merchandise": ratio,
         "mom_merchandise_growth": mom}
        for m, total, count, price, freight, gross, aov, ratio, mom in [
            ("2018-01-01", 1, 1, 100, 10, 110, 100, "0.100000", ""),
            ("2018-02-01", 2, 2, 50, 9, 59, 25, "0.180000", "-0.500000"),
            ("2018-03-01", 3, 2, 90, 11, 101, 45, "0.122222", "0.800000"),
            ("2018-04-01", 1, 0, "", "", "", "", "", ""),
        ]
    ]
    category = [
        {"purchase_month": m, "category": cat, "item_count": count, "attributed_orders": count,
         "merchandise_value_brl": price, "freight_value_brl": freight}
        for m, cat, count, price, freight in [
            ("2018-01-01", "A", 1, 60, 6), ("2018-01-01", "B", 1, 40, 4),
            ("2018-02-01", "A", 2, 50, 9), ("2018-03-01", "B", 2, 90, 11),
        ]
    ]
    states = [
        {"purchase_month": m, "customer_state": "SP", "commercial_orders": count,
         "merchandise_value_brl": price, "freight_value_brl": freight,
         "delivery_eligible_orders": count, "late_orders": late}
        for m, count, price, freight, late in [
            ("2018-01-01", 1, 100, 10, 0), ("2018-02-01", 2, 50, 9, 1),
            ("2018-03-01", 2, 90, 11, 0),
        ]
    ]
    stages = []
    for row in orders:
        reason = {"private-e": "not_delivered", "private-f": "missing_stage_timestamp"}.get(
            row["order_id"], ""
        )
        stages.append({
            **{k: row[k] for k in ("order_id", "purchase_month", "customer_state",
                                   "is_late", "is_delivery_eligible")},
            "stage_exclusion": reason,
            "approval_hours": "" if reason else 1,
            "dispatch_hours": "" if reason else 2,
            "transit_hours": "" if reason else 3,
        })
    stage_summary = [
        {"purchase_month": m, "delivery_class": label, "all_orders": total,
         "stage_eligible_orders": eligible, "stage_excluded_orders": total-eligible,
         "mean_approval_hours": 1 if eligible else "",
         "mean_dispatch_hours": 2 if eligible else "",
         "mean_transit_hours": 3 if eligible else ""}
        for m, label, total, eligible in [
            ("2018-01-01", "On time", 1, 1), ("2018-02-01", "On time", 1, 1),
            ("2018-02-01", "Late", 1, 1), ("2018-03-01", "On time", 3, 2),
            ("2018-04-01", "Unclassified", 1, 0),
        ]
    ]
    return {
        "commercial_order": orders,
        "commercial_item": items,
        "commercial_growth": growth,
        "commercial_category": category,
        "commercial_state": states,
        "customer_cohort": [
            {"cohort_month": "2018-02-01", "month_offset": 0,
             "cohort_size": 2, "active_customers": 2},
            {"cohort_month": "2018-02-01", "month_offset": 1,
             "cohort_size": 2, "active_customers": 1},
        ],
        "customer_segments": [
            {"as_of_date": "2018-04-15", "segment": label, "value_band": band,
             "customers": 1, "orders": count, "merchandise_value_brl": value}
            for label, band, count, value in [
                ("Active repeat", "Higher value", 2, 70),
                ("Older single purchase", "Higher value", 1, 100),
                ("Recent single purchase", "Lower value", 1, 20),
            ]
        ],
        "customer_repeat": [{"identified_customers": 3, "repeat_customers": 1}],
        "category_pareto": [
            {"category": "A", "merchandise_value_brl": 110, "freight_value_brl": 15,
             "item_count": 3, "value_share": "0.458333", "cumulative_value_share": "1.000000"},
            {"category": "B", "merchandise_value_brl": 130, "freight_value_brl": 15,
             "item_count": 3, "value_share": "0.541667", "cumulative_value_share": "0.541667"},
        ],
        "delivery_stages": stages,
        "stage_summary": stage_summary,
        "stage_exclusions": [
            {"stage_exclusion": "", "orders": 5},
            {"stage_exclusion": "not_delivered", "orders": 1},
            {"stage_exclusion": "missing_stage_timestamp", "orders": 1},
        ],
        "order_demand": [
            {"purchase_month": m, "orders_placed": count, "interior_month": interior}
            for m, count, interior in [
                ("2018-01-01", 1, 0), ("2018-02-01", 2, 1),
                ("2018-03-01", 3, 1), ("2018-04-01", 1, 0),
            ]
        ],
        "bi_checks": [{"check_id": k, "difference": 0} for k in sorted(CHECKS)],
    }


BASE = {
    "snapshot": {"id": 1, "validationRun": 1, "validationStatus": "Warning",
                 "manifestSha256": "a" * 64},
    "orders": {"all": 7, "delivered": 6, "eligible": 6, "late": 1},
}


def write_fixture(path, rows):
    entries = []
    for name, data in rows.items():
        file = path / (name + ".csv")
        with file.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
        entries.append({"filename": file.name, "row_count": len(data),
                        "sha256": hashlib.sha256(file.read_bytes()).hexdigest()})
    manifest = {
        "provenance": {"dataset_snapshot_id": 1, "validation_run_id": 1,
                       "validation_status": "Warning", "source_manifest_sha256": "a"*64},
        "files": entries,
    }
    (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


class BIAnalysisTests(unittest.TestCase):
    def test_reconciled_sales_retention_and_stages(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            write_fixture(path, fixture())
            b = build(path, BASE)
            self.assertEqual(b["overview"]["merchandise"], 240)
            self.assertEqual(b["overview"]["freight"], 30)
            self.assertEqual(b["overview"]["orders"], 5)
            self.assertEqual(b["overview"]["repeat"], 1)
            self.assertEqual(b["overview"]["missingCustomerOrders"], 1)
            self.assertEqual(b["cohorts"], [])  # privacy/interpretation threshold
            self.assertEqual(b["forecast"]["status"], "insufficient_history")
            self.assertEqual(b["stageExclusions"][""], 5)
            self.assertNotIn("private-", json.dumps(b))
            self.assertNotIn("customer-a", json.dumps(b))

    def test_hash_mismatch_and_snapshot_mismatch_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            write_fixture(path, fixture())
            wrong = BASE | {"snapshot": BASE["snapshot"] | {"manifestSha256": "b"*64}}
            with self.assertRaisesRegex(ValueError, "does not match"):
                build(path, wrong)
            with (path / "commercial_order.csv").open("a") as stream:
                stream.write("\n")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build(path, BASE)

    def test_rehashed_bad_amount_and_duplicate_keys_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            rows = fixture()
            rows["commercial_item"][0]["price"] = 61
            write_fixture(path, rows)
            with self.assertRaisesRegex(ValueError, "Order/item reconciliation"):
                build(path, BASE)
            rows = fixture()
            rows["commercial_order"].append(rows["commercial_order"][0])
            write_fixture(path, rows)
            with self.assertRaisesRegex(ValueError, "Duplicate order"):
                build(path, BASE)

    def test_each_derived_metric_is_independently_reconciled(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for table, row, field, value in [
                ("commercial_growth", 0, "merchandise_aov_brl", "100.01"),
                ("commercial_growth", 1, "freight_to_merchandise", "0.19"),
                ("commercial_growth", 1, "mom_merchandise_growth", "0.50"),
                ("commercial_growth", 0, "mom_merchandise_growth", "0"),
                ("commercial_growth", 3, "merchandise_aov_brl", "0"),
                ("category_pareto", 0, "value_share", "0.46"),
                ("category_pareto", 1, "cumulative_value_share", "1"),
            ]:
                with self.subTest(field=field, value=value):
                    rows = fixture()
                    rows[table][row][field] = value
                    write_fixture(path, rows)
                    with self.assertRaisesRegex(ValueError, "Monthly|Pareto"):
                        build(path, BASE)

    def test_tied_pareto_sql_endpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            rows = fixture()
            rows["commercial_item"][0]["price"] = 70
            rows["commercial_item"][1]["price"] = 30
            rows["commercial_category"][0]["merchandise_value_brl"] = 70
            rows["commercial_category"][1]["merchandise_value_brl"] = 30
            for row in rows["category_pareto"]:
                row.update(merchandise_value_brl=120, value_share="0.500000",
                           cumulative_value_share="1.000000")
            write_fixture(path, rows)
            self.assertEqual(build(path, BASE)["overview"]["merchandise"], 240)
            rows["category_pareto"][0]["cumulative_value_share"] = "0.500000"
            write_fixture(path, rows)
            with self.assertRaisesRegex(ValueError, "Pareto cumulative share"):
                build(path, BASE)

    def test_public_cohort_cell_policy(self):
        for size, active, offset, expected in [
            (40, 40, 0, 40), (40, 0, 1, 0), (40, 40, 1, 40),
            (40, 5, 1, None), (40, 35, 1, None), (60, 30, 1, 30),
            (100, 29, 1, None), (100, 71, 1, None),
        ]:
            with self.subTest(size=size, active=active, offset=offset):
                self.assertEqual(public_cohort_active(size, active, offset), expected)

    def test_sql_reconciliation_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            rows = fixture()
            rows["bi_checks"][0]["difference"] = 1
            write_fixture(path, rows)
            with self.assertRaisesRegex(ValueError, "SQL BI checks failed"):
                build(path, BASE)


class RawReconciliationTests(unittest.TestCase):
    def test_independent_raw_cents_and_duplicate_item_exclusion(self):
        orders = [
            {"order_id": "a", "customer_id": "c1", "order_status": "delivered",
             "order_purchase_timestamp": "2018-01-01 12:00:00"},
            {"order_id": "b", "customer_id": "c2", "order_status": "delivered",
             "order_purchase_timestamp": "2018-01-02 12:00:00"},
        ]
        customers = [
            {"customer_id": "c1", "customer_unique_id": "u1", "customer_state": "SP"},
            {"customer_id": "c2", "customer_unique_id": "u2", "customer_state": "RJ"},
        ]
        items = [
            {"order_id": "a", "order_item_id": "1", "price": "10.01", "freight_value": "2.03"},
            {"order_id": "a", "order_item_id": "2", "price": "0.02", "freight_value": "0.01"},
            {"order_id": "b", "order_item_id": "1", "price": "10", "freight_value": "2"},
            {"order_id": "b", "order_item_id": "01", "price": "10", "freight_value": "2"},
        ]
        bi = [
            {"order_id": "a", "item_count": "2", "commercial_exclusion": "",
             "customer_unique_id": "u1", "customer_state": "SP",
             "merchandise_value": "10.03", "freight_value": "2.04"},
            {"order_id": "b", "item_count": "1",
             "commercial_exclusion": "invalid_or_duplicate_items",
             "customer_unique_id": "u2", "customer_state": "RJ",
             "merchandise_value": "", "freight_value": ""},
        ]
        result = raw_reconcile(orders, items, customers, bi)
        self.assertEqual(result["merchandise_cents"], 1003)
        self.assertEqual(result["freight_cents"], 204)
        self.assertEqual(result["excluded_orders"], 1)
        bi[0]["merchandise_value"] = "10.04"
        with self.assertRaisesRegex(ValueError, "Raw order money mismatch"):
            raw_reconcile(orders, items, customers, bi)

    def test_duplicate_and_orphan_raw_keys_fail_closed(self):
        order = {"order_id": "a", "customer_id": "c1"}
        customer = {"customer_id": "c1"}
        item = {"order_id": "missing"}
        for orders, items, customers, message in [
            ([order, order], [], [customer], "Duplicate raw order key"),
            ([order], [], [customer, customer], "Duplicate raw customer key"),
            ([order], [], [], "Orphan order/customer"),
            ([order], [item], [customer], "Orphan item/order"),
        ]:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    raw_reconcile(orders, items, customers, [])

    def test_baseline_executive_report(self):
        source = Path(__file__).resolve().parents[1] / "site/data/snapshot.json"
        snapshot = json.loads(source.read_text(encoding="utf-8"))
        text = report(snapshot | {"bi": None})
        self.assertIn("1,711 historical late orders", text)
        self.assertIn("93.23%", text)
        self.assertIn("Not yet published", text)


class PaymentTests(unittest.TestCase):
    def test_split_payment_records_are_not_order_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            write_fixture(path, fixture())
            payments = path / "payments.csv"
            payments.write_text(
                "order_id,payment_sequential,payment_type,payment_installments,payment_value\n"
                "private-a,1,credit_card,3,100.00\n"
                "private-a,2,voucher,1,10.00\n"
                "private-b,1,boleto,1,35.00\n"
                "unknown-order,1,debit_card,1,1.00\n",
                encoding="utf-8",
            )
            digest = hashlib.sha256(payments.read_bytes()).hexdigest()
            report = analyze(payments, digest, path)
            self.assertEqual(report["matched_orders"], 2)
            self.assertEqual(report["matched_payment_records"], 3)
            self.assertEqual(report["unmatched_payment_records"], 1)
            self.assertEqual(report["matched_payment_value_brl"], 145)
            self.assertEqual(report["commercial_order_comparison"]["exact_item_plus_freight_matches"], 2)
            self.assertNotIn("private-a", json.dumps(report))
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                analyze(payments, "a"*64, path)
            with payments.open("a") as stream:
                stream.write("private-a,1,credit_card,3,100.00\n")
            digest = hashlib.sha256(payments.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "Duplicate payment key"):
                analyze(payments, digest, path)


class ForecastTests(unittest.TestCase):
    def test_holdout_is_not_used_for_model_selection(self):
        months = []
        m = "2017-01"
        for i in range(24):
            months.append({"month": m, "orders": 100 + (i % 12) * 8})
            m = next_month(m)
        first = forecast(months)
        self.assertEqual(first["selected_model"], "seasonal_naive_12")
        self.assertEqual(first["holdout"]["seasonal_naive_12"]["mae"], 0)
        changed = [dict(row) for row in months]
        changed[-3:] = [row | {"orders": 10000} for row in changed[-3:]]
        second = forecast(changed)
        self.assertEqual(first["validation"], second["validation"])
        self.assertEqual(first["selected_model"], second["selected_model"])
        self.assertNotEqual(first["holdout"], second["holdout"])
        self.assertEqual(first["next_month"], "2019-01")

    def test_missing_month_and_short_history(self):
        self.assertEqual(forecast([{"month": "2018-01", "orders": 1}])["status"],
                         "insufficient_history")
        with self.assertRaisesRegex(ValueError, "non-contiguous"):
            forecast([{"month": "2018-01", "orders": 1}, {"month": "2018-03", "orders": 2}])


if __name__ == "__main__":
    unittest.main()
