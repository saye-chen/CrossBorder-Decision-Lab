#!/usr/bin/env python3
"""Restate attributed orders into mature revenue and contribution profit."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

COST_FIELDS = ["discount", "refund", "chargeback", "tax", "cogs", "fulfillment", "platform_fee", "service_cost", "ad_spend"]
ALL_FIELDS = ["gross_revenue", *COST_FIELDS]


def amount(row: dict, key: str, row_number: int) -> float:
    try:
        value = float(row.get(key, 0) or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"row {row_number}: invalid {key}") from exc
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"row {row_number}: {key} must be finite and non-negative")
    return value


def restate(rows: list[dict]) -> dict:
    totals = defaultdict(float)
    currencies = set()
    maturity_counts = defaultdict(int)
    order_ids = set()
    parent_buckets: dict[str, dict[str, float]] = {}
    purchased_sku_buckets: dict[tuple[str, str], dict[str, float]] = {}
    promoted_sku_buckets: dict[tuple[str, str], dict[str, float]] = {}

    for row_number, row in enumerate(rows, 2):
        order_id = str(row.get("order_id", f"row-{row_number}"))
        if order_id in order_ids:
            raise ValueError(f"row {row_number}: duplicate order_id {order_id}")
        order_ids.add(order_id)
        currency = str(row.get("currency", "UNSPECIFIED"))
        currencies.add(currency)
        maturity = str(row.get("maturity", "mature"))
        if maturity not in {"mature", "immature", "excluded"}:
            raise ValueError(f"row {row_number}: invalid maturity")
        maturity_counts[maturity] += 1
        values = {key: amount(row, key, row_number) for key in ALL_FIELDS}
        if maturity == "excluded":
            continue
        for key, value in values.items():
            totals[key] += value

        parent_id = str(row.get("parent_asin") or "").strip()
        if parent_id:
            pb = parent_buckets.setdefault(
                parent_id,
                {"gross_revenue": 0.0, "net_revenue": 0.0, "pre_ad": 0.0, "post_ad": 0.0,
                 "ad_spend": 0.0, "direct_net": 0.0, "halo_net": 0.0, "orders": 0.0},
            )
            row_net = values["gross_revenue"] - sum(values[k] for k in ("discount", "refund", "chargeback", "tax"))
            row_pre = row_net - sum(values[k] for k in ("cogs", "fulfillment", "platform_fee", "service_cost"))
            row_post = row_pre - values["ad_spend"]
            pb["gross_revenue"] += values["gross_revenue"]
            pb["net_revenue"] += row_net
            pb["pre_ad"] += row_pre
            pb["post_ad"] += row_post
            pb["ad_spend"] += values["ad_spend"]
            pb["orders"] += 1
            promoted = str(row.get("promoted_sku") or "").strip()
            purchased = str(row.get("purchased_sku") or "").strip()
            is_halo = bool(promoted and purchased and promoted != purchased)
            if is_halo:
                pb["halo_net"] += row_net
            else:
                pb["direct_net"] += row_net

            # Attribute product margin to purchased SKU and ad spend strictly to promoted SKU.
            purchased_key = (parent_id, purchased or promoted or "DEFAULT")
            psb = purchased_sku_buckets.setdefault(
                purchased_key, {"net_revenue": 0.0, "pre_ad": 0.0, "direct_pre_ad": 0.0, "halo_pre_ad": 0.0}
            )
            psb["net_revenue"] += row_net
            psb["pre_ad"] += row_pre
            if is_halo:
                psb["halo_pre_ad"] += row_pre
            else:
                psb["direct_pre_ad"] += row_pre

            promoted_key = (parent_id, promoted or purchased or "DEFAULT")
            prb = promoted_sku_buckets.setdefault(
                promoted_key,
                {"ad_spend": 0.0, "direct_pre_ad": 0.0, "halo_pre_ad": 0.0},
            )
            prb["ad_spend"] += values["ad_spend"]
            if is_halo:
                prb["halo_pre_ad"] += row_pre
            else:
                prb["direct_pre_ad"] += row_pre

    if len(currencies) > 1:
        raise ValueError("multiple currencies require prior FX normalization")
    net = totals["gross_revenue"] - sum(totals[key] for key in ["discount", "refund", "chargeback", "tax"])
    pre_ad = net - sum(totals[key] for key in ["cogs", "fulfillment", "platform_fee", "service_cost"])
    post_ad = pre_ad - totals["ad_spend"]
    mature = maturity_counts["immature"] == 0
    out = {
        "rows": len(rows),
        "currency": next(iter(currencies), "UNSPECIFIED"),
        "maturity_counts": dict(maturity_counts),
        **{key: round(totals[key], 6) for key in ALL_FIELDS},
        "mature_net_revenue": round(net, 6),
        "pre_ad_contribution_profit": round(pre_ad, 6),
        "ad_contribution_profit": round(post_ad, 6),
        "ad_contribution_margin_rate": round(post_ad / net, 6) if net else None,
        "status": "mature" if mature else "provisional",
        "decision_limit": None if mature else "Do not validate Scale/Stop until immature orders settle",
    }
    if parent_buckets:
        parent_summary = {}
        for parent_id, pb in sorted(parent_buckets.items()):
            promoted_summary = {}
            loss_leader_children = []
            for (pid, sku), prb in sorted(promoted_sku_buckets.items()):
                if pid != parent_id:
                    continue
                direct_post_ad = prb["direct_pre_ad"] - prb["ad_spend"]
                total_post_ad = prb["direct_pre_ad"] + prb["halo_pre_ad"] - prb["ad_spend"]
                promoted_summary[sku] = {
                    "ad_spend": round(prb["ad_spend"], 6),
                    "direct_pre_ad": round(prb["direct_pre_ad"], 6),
                    "halo_pre_ad": round(prb["halo_pre_ad"], 6),
                    "standalone_post_ad": round(direct_post_ad, 6),
                    "total_attributed_post_ad": round(total_post_ad, 6),
                }
                if direct_post_ad < -1e-9:
                    loss_leader_children.append(sku)
            loss_leader_children.sort()
            parent_summary[parent_id] = {
                "orders": int(pb["orders"]),
                "mature_net_revenue": round(pb["net_revenue"], 6),
                "direct_sku_net_revenue": round(pb["direct_net"], 6),
                "halo_sku_net_revenue": round(pb["halo_net"], 6),
                "halo_share": round(pb["halo_net"] / pb["net_revenue"], 6) if pb["net_revenue"] else 0.0,
                "pre_ad_contribution_profit": round(pb["pre_ad"], 6),
                "ad_contribution_profit": round(pb["post_ad"], 6),
                "ad_spend": round(pb["ad_spend"], 6),
                "promoted_sku_ledger": promoted_summary,
                "loss_leader_child_skus": loss_leader_children,
                "parent_viable": pb["post_ad"] > 0,
            }
        out["parent_halo_ledger"] = parent_summary
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8-sig", newline="") as handle:
            result = restate(list(csv.DictReader(handle)))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
