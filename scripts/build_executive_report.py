"""Write a management briefing from the documented or reconciled BI snapshot.

Generate locally after the snapshot candidate passes review. No causal claims,
profit estimates or future-business projections are inferred.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def pct(n, d):
    return f"{100*n/d:.2f}%" if d else "Not available"


def brl(value):
    return f"BRL {value:,.2f}"


def markdown_text(value):
    return str(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def report(snapshot):
    base, orders = snapshot["snapshot"], snapshot["orders"]
    if orders["onTime"] + orders["late"] != orders["eligible"]:
        raise ValueError("Delivery outcome reconciliation failed")
    if snapshot["quality"]["failedChecks"] or (
        snapshot["quality"]["reconciliationPassed"] != snapshot["quality"]["reconciliationTotal"]
    ):
        raise ValueError("Baseline reconciliation failed")
    on_time, late = orders["onTime"], orders["late"]
    eligible = orders["eligible"]
    target = (eligible * 95 + 99) // 100
    needed = max(0, target - on_time)
    sp_rj = sum(r["late"] for r in snapshot["regions"] if r["code"] in {"SP", "RJ"})
    first, second = snapshot["reviews"]
    lines = [
        "# DeliveryIQ | Executive recommendations",
        "",
        f"Historical purchase period: **{base['period']}**. Snapshot {base['id']}; "
        f"validation run {base['validationRun']}; status {base['validationStatus']}.",
        "",
        "## Executive summary",
        "",
        f"- {eligible:,} eligible delivery orders; {pct(on_time,eligible)} on time "
        f"and {late:,} late.",
        f"- Median late-order delay: {snapshot['daysLate']['median']:.0f} days; "
        f"P90: {snapshot['daysLate']['p90']:.0f} days.",
        f"- São Paulo and Rio de Janeiro account for {pct(sp_rj,late)} of distinct late orders.",
        f"- One-star share among usable reviews: {pct(second['oneStar'],second['usable'])} "
        f"late vs {pct(first['oneStar'],first['usable'])} on time. Association only.",
        "",
        "## Prioritized actions",
        "",
        "| Priority | Action | Suggested owner | Success measure |",
        "| --- | --- | --- | --- |",
        "| P0 | Investigate high-volume and high-rate regions separately | Logistics operations | "
        "Late volume, late rate, median and P90 days late |",
        "| P0 | Review the short promise-window cohort; pilot changes prospectively | "
        "Fulfillment planning | Eligible volume, on-time rate, promise length |",
        f"| P1 | Model a 95% on-time target; {needed:,} historical late orders would need to "
        "convert at fixed volume | Operations leadership | Required additional on-time orders |",
        "| P1 | Investigate lower review scores and operational confounders | Customer experience | "
        "Selected-review coverage and one-star share |",
        "",
        "The scenario is arithmetic only; no effect size, cost, or causal result is assumed.",
        "",
    ]
    b = snapshot.get("bi")
    if b is None:
        lines += [
            "## Commercial intelligence",
            "",
            "Not yet published. The commercial, customer and forecasting modules require "
            "a reconciled data export. No sales figures are inferred from delivery counts.",
            "",
        ]
    else:
        p, o = b["provenance"], b["overview"]
        if (p["snapshotId"], p["manifestSha256"]) != (
            base["id"], base["manifestSha256"]
        ) or p["reconciliation"] != "passed" or p["biChecks"] != 7 or (
            p["validationStatus"] not in {"Passed","Warning"} or
            p.get("rawOrdersReconciled") != orders["all"]
        ):
            raise ValueError("BI evidence does not match the delivery snapshot")
        if o["orders"] + o["excluded"] != orders["all"]:
            raise ValueError("Commercial population mismatch")
        lines += [
            "## Commercial intelligence",
            "",
            f"BI validation run {p['validationRun']}; status {p['validationStatus']}.",
            "",
            f"- Eligible commercial orders: {o['orders']:,}; excluded: {o['excluded']:,}.",
            f"- Merchandise value: {brl(o['merchandise'])}; freight charged: {brl(o['freight'])}.",
            f"- Merchandise AOV: {brl(o['merchandise']/o['orders']) if o['orders'] else 'Not available'}.",
            f"- Freight / merchandise: {pct(o['freight'],o['merchandise'])}.",
            f"- Observed repeat customers: {o['repeat']:,} / {o['customers']:,} "
            f"({pct(o['repeat'],o['customers'])}); snapshot as of {o['asOf']}.",
            "",
            "### Commercial follow-up",
            "",
        ]
        totals = {}
        for row in b["categories"]:
            totals[row["category"]] = totals.get(row["category"],0) + round(row["merchandise"]*100)
        top = sorted(totals.items(), key=lambda r: (-r[1],r[0]))[:5]
        if top:
            lines.append("- Investigate category concentration: " + ", ".join(
                f"{markdown_text(name)} ({brl(value/100)})" for name, value in top
            ) + ". Prioritize by merchandise value, order/item volume and service quality; not margin.")
        lines += [
            "- Use freight-to-merchandise ratios to flag categories for review; "
            "customer freight charges are not carrier costs.",
            "- Segment repeat and single-purchase customers using observed RFM bands; "
            "evaluate any retention intervention prospectively.",
            "- Compare complete workflow stage timings for late versus on-time orders; "
            "control for geography and product mix before asserting causes.",
        ]
        f = b["forecast"]
        if f["status"] == "evaluated":
            model = f["selected_model"]
            score = f["holdout"][model]
            lines.append(
                f"- Historical demand model: {model}; three-fold holdout MAE "
                f"{score['mae']:.2f} orders. Use error metrics to compare models, not to claim "
                "accuracy on current demand."
            )
        else:
            lines.append("- Forecast is unavailable or underpowered: " + f["status"] + ".")
        lines.append("")
    lines += [
        "## Limitations and evidence",
        "",
        "- Historical public marketplace sample; not current Olist operations.",
        "- Delivery eligibility, duration eligibility and commercial eligibility differ.",
        "- Merchandise and freight are item values, not recognized revenue, net cash or profit.",
        "- Seller/category attributed orders can overlap. Customer cohorts use first observed purchase.",
        "- Boundary months may be incomplete. Missing timestamps and identities are explicit.",
        f"- Source manifest: `{base['manifestSha256']}`.",
        "- See docs/KPI_DEFINITIONS.md and docs/ANALYSIS_FINDINGS.md for baseline definitions.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=Path("site/data/snapshot.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[1] / "site"):
        raise ValueError("Generate the executive report outside the public site")
    data = json.loads(args.snapshot.read_text(encoding="utf-8"))
    content = report(data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(content)
    print("Executive report generated for review.")


if __name__ == "__main__":
    main()
