"""Export private business-intelligence inputs, atomically bound to one validated snapshot."""

from __future__ import annotations

import argparse
from pathlib import Path

from olist_delivery.database import database_connection, safe_database_error
from olist_delivery.export import ExportSpec, export_reporting_views


def spec(name: str, view: str, columns: str, ordering: str) -> ExportSpec:
    return ExportSpec(
        name + ".csv", view, tuple(columns.split()), tuple(ordering.split())
    )


BI_SPECS = (
    spec(
        "commercial_order", "analytics.vw_commercial_order",
        "order_id customer_unique_id customer_state purchase_month order_purchase_timestamp "
        "is_delivered is_delivery_eligible is_late item_count commercial_exclusion "
        "merchandise_value freight_value", "order_id",
    ),
    spec(
        "commercial_item", "analytics.vw_commercial_item",
        "order_id order_item_id product_id seller_id category price freight_value is_valid",
        "order_id order_item_id",
    ),
    spec(
        "commercial_growth", "reporting.vw_commercial_growth",
        "purchase_month all_orders commercial_orders excluded_orders merchandise_value_brl "
        "freight_value_brl gross_order_value_brl merchandise_aov_brl freight_to_merchandise "
        "mom_merchandise_growth", "purchase_month",
    ),
    spec(
        "commercial_category", "reporting.vw_commercial_category",
        "purchase_month category item_count attributed_orders merchandise_value_brl freight_value_brl",
        "purchase_month category",
    ),
    spec(
        "commercial_state", "reporting.vw_commercial_state",
        "purchase_month customer_state commercial_orders merchandise_value_brl freight_value_brl "
        "delivery_eligible_orders late_orders", "purchase_month customer_state",
    ),
    spec(
        "customer_cohort", "reporting.vw_customer_cohort_matrix",
        "cohort_month month_offset cohort_size active_customers", "cohort_month month_offset",
    ),
    spec(
        "customer_segments", "reporting.vw_rfm_segments",
        "as_of_date segment value_band customers orders merchandise_value_brl",
        "as_of_date segment value_band",
    ),
    spec(
        "customer_repeat", "reporting.vw_customer_repeat_summary",
        "as_of_date identified_customers repeat_customers repeat_purchase_rate", "as_of_date",
    ),
    spec(
        "category_pareto", "reporting.vw_category_pareto",
        "category merchandise_value_brl freight_value_brl item_count value_share "
        "cumulative_value_share", "category",
    ),
    spec(
        "delivery_stages", "analytics.vw_delivery_stages",
        "order_id purchase_month customer_state is_late is_delivery_eligible stage_exclusion "
        "approval_hours dispatch_hours transit_hours", "order_id",
    ),
    spec(
        "stage_summary", "reporting.vw_delivery_stage_summary",
        "purchase_month delivery_class all_orders stage_eligible_orders stage_excluded_orders "
        "mean_approval_hours mean_dispatch_hours mean_transit_hours", "purchase_month delivery_class",
    ),
    spec(
        "stage_exclusions", "reporting.vw_delivery_stage_exclusions",
        "stage_exclusion orders", "stage_exclusion",
    ),
    spec(
        "order_demand", "reporting.vw_order_demand_monthly",
        "purchase_month orders_placed interior_month", "purchase_month",
    ),
    spec(
        "bi_checks", "reporting.vw_bi_checks",
        "check_id difference", "check_id",
    ),
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        with database_connection() as connection:
            manifest = export_reporting_views(
                connection, args.output_directory, specs=BI_SPECS, require_bi_checks=True
            )
    except Exception as exc:
        print(f"BI export failed: {safe_database_error(exc)}")
        return 1
    print(f"Private BI export succeeded. Manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
