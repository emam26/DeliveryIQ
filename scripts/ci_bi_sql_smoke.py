"""Exercise the full BI pipeline on CI-only synthetic data in a disposable SQL instance.

Never run against a developer's real database. No real customer data, generated
export, or synthetic candidate is committed or published.
"""

from __future__ import annotations

import csv
import json
import os
import re
import tempfile
import time
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pyodbc

from olist_delivery.config import build_odbc_connection_string, load_database_settings
from olist_delivery.database import database_connection
from olist_delivery.datasets import DATASET_SPECS
from olist_delivery.export import export_reporting_views
from olist_delivery.inventory import build_inventory
from olist_delivery.load_data import load_required_files
from olist_delivery.metrics import aggregate_delivery_metrics
from olist_delivery.validation import reconcile_metric_values, run_sql_validation
from scripts.build_bi_snapshot import build
from scripts.export_business_intelligence import BI_SPECS
from scripts.validate_bi_raw import validate
from scripts.validate_metrics import _sql_metrics

ROOT = Path(__file__).resolve().parents[1]


def deploy(settings):
    master = replace(settings, database="master", timeout_seconds=5)
    connection = None
    for _ in range(90):
        try:
            connection = pyodbc.connect(build_odbc_connection_string(master), autocommit=True)
            break
        except pyodbc.Error:
            time.sleep(2)
    if connection is None:
        raise RuntimeError("Disposable SQL Server never became ready")
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT DB_ID(N'OlistDeliveryAnalytics')")
        if cursor.fetchone()[0] is not None:
            raise RuntimeError("Refusing to use a preexisting database")
        for prefix in ("000", "001", "002", "003", "004", "005", "007", "008", "010", "011"):
            path = next((ROOT / "sql").glob(prefix + "_*.sql"))
            if prefix == "001":
                cursor.execute("USE [OlistDeliveryAnalytics]")
            for batch in re.split(
                r"(?im)^\s*GO\s*(?:--[^\n]*)?$", path.read_text(encoding="utf-8")
            ):
                if batch.strip():
                    cursor.execute(batch)
                    while cursor.nextset():
                        pass
            print("Deployed", path.name, flush=True)
    finally:
        connection.close()


def synthetic_sources(directory):
    """20 months, repeated customer identities, exact cents and tied categories."""
    rows = {spec.name: [] for spec in DATASET_SPECS}
    rows["sellers"] = [
        dict(
            seller_id="synthetic-seller",
            seller_zip_code_prefix="01000",
            seller_city="sao paulo",
            seller_state="SP",
        )
    ]
    for index in range(2):
        rows["products"].append(
            dict(
                product_id=f"synthetic-product-{index}",
                product_category_name=f"category-{index}",
                product_name_lenght="10",
                product_description_lenght="20",
                product_photos_qty="1",
                product_weight_g="100",
                product_length_cm="10",
                product_height_cm="5",
                product_width_cm="5",
            )
        )

    def stamp(value):
        return value.strftime("%Y-%m-%d %H:%M:%S")

    for month_index in range(20):
        purchase = datetime(2017 + month_index // 12, month_index % 12 + 1, 5, 9)
        # The large interior cohort is followed by a small returning group.
        count = 32 if month_index == 1 else 4 + month_index % 5
        for index in range(count):
            order = f"synthetic-order-{month_index}-{index}"
            customer = f"synthetic-customer-{month_index}-{index}"
            identity = f"person-{month_index}-{index}"
            if month_index == 2 and index < 2:
                identity = f"person-1-{index}"
            late = index % 3 == 0
            delivered = purchase + timedelta(days=8 if late else 3)
            estimated = purchase + timedelta(days=5)
            rows["orders"].append(
                dict(
                    order_id=order,
                    customer_id=customer,
                    order_status="delivered",
                    order_purchase_timestamp=stamp(purchase),
                    order_approved_at=stamp(purchase + timedelta(hours=1)),
                    order_delivered_carrier_date=stamp(purchase + timedelta(days=1)),
                    order_delivered_customer_date=stamp(delivered),
                    order_estimated_delivery_date=stamp(estimated),
                )
            )
            rows["customers"].append(
                dict(
                    customer_id=customer,
                    customer_unique_id=identity,
                    customer_zip_code_prefix="01000",
                    customer_city="sao paulo",
                    customer_state="SP",
                )
            )
            for product_index in range(2):
                rows["order_items"].append(
                    dict(
                        order_id=order,
                        order_item_id=str(product_index + 1),
                        product_id=f"synthetic-product-{product_index}",
                        seller_id="synthetic-seller",
                        shipping_limit_date=stamp(purchase + timedelta(days=2)),
                        price="10.01",
                        freight_value="2.03",
                    )
                )
            rows["reviews"].append(
                dict(
                    review_id=f"review-{month_index}-{index}",
                    order_id=order,
                    review_score="2" if late else "5",
                    review_comment_title="",
                    review_comment_message="",
                    review_creation_date=stamp(delivered + timedelta(days=1)),
                    review_answer_timestamp=stamp(delivered + timedelta(days=2)),
                )
            )
    directory.mkdir()
    for spec in DATASET_SPECS:
        with (directory / spec.filename).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=spec.columns)
            writer.writeheader()
            writer.writerows(rows[spec.name])
    return rows["orders"]


def main():
    settings = load_database_settings(load_dotenv_file=False)
    if not (
        os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("DELIVERYIQ_DISPOSABLE_SQL") == "1"
        and settings.host == "127.0.0.1"
        and settings.port == 1433
        and settings.database == "OlistDeliveryAnalytics"
        and settings.user == "sa"
    ):
        raise RuntimeError("CI-only disposable SQL Server guard failed")
    deploy(settings)
    with tempfile.TemporaryDirectory(prefix="deliveryiq-ci-") as tmp:
        root = Path(tmp)
        raw = root / "raw"
        orders = synthetic_sources(raw)
        inventory = build_inventory(raw)
        if inventory.status == "failed":
            raise RuntimeError("Synthetic source inventory failed")
        with database_connection(settings) as connection:
            results = load_required_files(connection, raw, inventory, batch_size=100)
            assert len(results) == 6
            replay = load_required_files(connection, raw, inventory, batch_size=100)
            assert all(result.status == "skipped" for result in replay)
            findings = run_sql_validation(connection)
            assert findings and all(row[2] in {"Passed", "Warning"} for row in findings)
            metrics = aggregate_delivery_metrics(orders)
            comparisons = reconcile_metric_values(metrics, _sql_metrics(connection), tolerance=1e-4)
            assert all(row.status == "Passed" for row in comparisons), comparisons
            connection.rollback()
            baseline = root / "baseline"
            bi = root / "bi"
            export_reporting_views(connection, baseline)
            export_reporting_views(connection, bi, specs=BI_SPECS, require_bi_checks=True)

        raw_evidence = validate(raw, baseline, bi)
        provenance = json.loads((bi / "manifest.json").read_text(encoding="utf-8"))["provenance"]
        snapshot = {
            "snapshot": {
                "id": provenance["dataset_snapshot_id"],
                "manifestSha256": provenance["source_manifest_sha256"],
                "validationRun": provenance["validation_run_id"],
            },
            "orders": {
                "all": metrics["source_order_count"],
                "delivered": metrics["delivered_order_count"],
                "eligible": metrics["eligible_order_count"],
                "late": metrics["late_order_count"],
            },
        }
        result = build(bi, snapshot)
        assert raw_evidence["reconciliation"]["merchandise_cents"] == len(orders) * 2002
        assert raw_evidence["reconciliation"]["freight_cents"] == len(orders) * 406
        assert round(result["overview"]["merchandise"] * 100) == len(orders) * 2002
        assert result["overview"]["repeat"] == 2
        assert result["forecast"]["status"] == "evaluated"
        assert any(cell["active"] is None for cell in result["cohorts"])
        assert any(cell["offset"] > 0 and cell["active"] == 0 for cell in result["cohorts"])
        print("Synthetic SQL deployment, idempotent load, validation, baseline reconciliation,")
        print("seven BI checks, raw reconciliation, Pareto ties, cohorts and forecast passed.")


if __name__ == "__main__":
    main()
