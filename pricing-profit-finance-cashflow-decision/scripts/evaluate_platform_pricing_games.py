#!/usr/bin/env python3
"""Deterministic platform pricing game models: Temu/SHEIN supply-quote equilibrium and Amazon Buy Box / Fair-Pricing guard."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

from ppfc_common import PPFCError, dec, exact, rate


def temu_shein_supply_floor(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate candidate supply prices under platform price-approval probability and quality/return penalties."""
    unit_cogs = dec(payload.get("unit_cogs"), "unit_cogs", nonnegative=True)
    origin_handling = dec(payload.get("origin_handling_per_unit", "0"), "origin_handling_per_unit", nonnegative=True)
    return_penalty_rate = rate(payload.get("return_penalty_rate", "0"), "return_penalty_rate")
    return_penalty_per_unit = dec(payload.get("return_penalty_per_unit", "0"), "return_penalty_per_unit", nonnegative=True)
    quality_fine_rate = rate(payload.get("quality_fine_rate", "0"), "quality_fine_rate")
    capital_cost_rate = rate(payload.get("capital_lockup_cost_rate", "0"), "capital_lockup_cost_rate")
    min_margin_rate = rate(payload.get("min_acceptable_margin_rate", "0"), "min_acceptable_margin_rate")
    expected_units = dec(payload.get("expected_volume_units", "1"), "expected_volume_units", nonnegative=True)
    if expected_units <= 0:
        raise PPFCError("expected_volume_units must be positive")

    quotes = payload.get("candidate_quotes")
    if not isinstance(quotes, list) or not quotes:
        raise PPFCError("candidate_quotes must be a non-empty list")

    evaluated = []
    for index, q in enumerate(quotes):
        supply_price = dec(q.get("supply_price"), f"candidate_quotes[{index}].supply_price", nonnegative=True)
        if supply_price <= 0:
            raise PPFCError(f"candidate_quotes[{index}].supply_price must be positive")
        approval_prob = rate(q.get("approval_probability"), f"candidate_quotes[{index}].approval_probability")
        unit_cost_all_in = (
            unit_cogs
            + origin_handling
            + (return_penalty_rate * return_penalty_per_unit)
            + (supply_price * quality_fine_rate)
            + (unit_cogs * capital_cost_rate)
        )
        unit_contrib = supply_price - unit_cost_all_in
        margin_rate = unit_contrib / supply_price
        viable = unit_contrib > 0 and margin_rate >= min_margin_rate
        expected_total_contrib = unit_contrib * expected_units * approval_prob if viable else Decimal("0")
        evaluated.append(
            {
                "supply_price": exact(supply_price),
                "approval_probability": exact(approval_prob),
                "all_in_unit_cost": exact(unit_cost_all_in),
                "unit_contribution": exact(unit_contrib),
                "margin_rate": exact(margin_rate),
                "viable": viable,
                "expected_contribution": exact(expected_total_contrib),
                "decision": "accept_candidate" if viable else "walk_away_reject",
            }
        )

    viable_quotes = [row for row in evaluated if row["viable"]]
    best = (
        max(viable_quotes, key=lambda row: (Decimal(row["expected_contribution"]), Decimal(row["supply_price"])))
        if viable_quotes
        else None
    )
    walk_away_floor = min((Decimal(row["supply_price"]) for row in viable_quotes), default=None)
    return {
        "model": "temu_shein_supply_equilibrium",
        "status": "validated" if best is not None else "blocked_all_quotes_below_floor",
        "minimum_viable_supply_price": exact(walk_away_floor) if walk_away_floor is not None else None,
        "recommended_quote": best,
        "evaluated_quotes": evaluated,
    }


def amazon_buy_box_and_fair_pricing_guard(payload: dict[str, Any]) -> dict[str, Any]:
    """Screen Buy Box / Marketplace Fair Pricing risk and linked-marketplace price parity.

    Amazon does not publish a universal fixed fair-pricing percentage threshold, so without a verified
    `policy_source_ref` ceiling this guard emits evidence-backed risk warnings instead of hard-blocking.
    """
    proposed = dec(payload.get("proposed_price"), "proposed_price", nonnegative=True)
    if proposed <= 0:
        raise PPFCError("proposed_price must be positive")
    ext_ref = dec(payload.get("external_reference_price"), "external_reference_price", nonnegative=True)
    has_explicit_tolerance = "fair_pricing_tolerance_rate" in payload and payload["fair_pricing_tolerance_rate"] is not None
    policy_source_ref = str(payload.get("policy_source_ref", "")).strip()
    max_premium_rate = (
        rate(payload["fair_pricing_tolerance_rate"], "fair_pricing_tolerance_rate")
        if has_explicit_tolerance
        else None
    )
    current_buy_box = dec(payload.get("current_buy_box_price", str(ext_ref)), "current_buy_box_price", nonnegative=True)

    fair_pricing_ceiling = (
        ext_ref * (Decimal("1") + max_premium_rate)
        if max_premium_rate is not None
        else None
    )
    exceeds_tolerance = bool(
        max_premium_rate is not None
        and (
            proposed > ext_ref * (Decimal("1") + max_premium_rate)
            or (current_buy_box > 0 and proposed > current_buy_box * (Decimal("1") + max_premium_rate))
        )
    )
    exceeds_raw_ref = proposed > ext_ref or (current_buy_box > 0 and proposed > current_buy_box)
    # Without explicit tolerance + verifiable policy reference, treat price premium strictly as advisory warning.
    buy_box_suppression_risk = exceeds_tolerance if max_premium_rate is not None else exceeds_raw_ref
    verified_policy_block = bool(policy_source_ref and max_premium_rate is not None and exceeds_tolerance)

    cross_sites = payload.get("linked_marketplaces", [])
    cross_site_alerts = []
    floor_breaches = []
    for site in cross_sites:
        site_id = str(site.get("marketplace", "")).strip()
        if not site_id:
            raise PPFCError("linked_marketplaces entries require marketplace id")
        site_price = dec(site.get("current_price_in_reporting_currency"), f"{site_id}.current_price_in_reporting_currency", nonnegative=True)
        site_floor = dec(site.get("min_profitable_price_in_reporting_currency"), f"{site_id}.min_profitable_price_in_reporting_currency", nonnegative=True)
        if proposed < site_floor:
            alert = {
                "marketplace": site_id,
                "issue": "cross_site_parity_breaches_profitable_floor",
                "site_current_price": exact(site_price),
                "site_profitable_floor": exact(site_floor),
                "proposed_price": exact(proposed),
            }
            cross_site_alerts.append(alert)
            floor_breaches.append(alert)
        elif proposed < site_price:
            cross_site_alerts.append(
                {
                    "marketplace": site_id,
                    "issue": "cross_site_parity_undercuts_site_price",
                    "site_current_price": exact(site_price),
                    "site_profitable_floor": exact(site_floor),
                    "proposed_price": exact(proposed),
                }
            )
        elif proposed > site_price:
            cross_site_alerts.append(
                {
                    "marketplace": site_id,
                    "issue": "cross_site_price_exceeds_linked_marketplace",
                    "site_current_price": exact(site_price),
                    "site_profitable_floor": exact(site_floor),
                    "proposed_price": exact(proposed),
                }
            )

    blockers = []
    risk_warnings = []
    if verified_policy_block:
        blockers.append("BUY_BOX_OR_FAIR_PRICING_SUPPRESSION_RISK")
    elif buy_box_suppression_risk:
        risk_warnings.append(
            {
                "code": "BUY_BOX_OR_FAIR_PRICING_PREMIUM_ADVISORY",
                "reason": (
                    "Proposed price exceeds external reference/buy-box price without an Amazon-published "
                    "universal % rule or verified policy_source_ref ceiling; treat as evidence-backed pricing risk."
                ),
                "external_reference_price": exact(ext_ref),
                "current_buy_box_price": exact(current_buy_box),
                "proposed_price": exact(proposed),
            }
        )
    if floor_breaches:
        blockers.append("CROSS_MARKETPLACE_PRICE_EROSION")
    if any(a["issue"] in {"cross_site_parity_undercuts_site_price", "cross_site_price_exceeds_linked_marketplace"} for a in cross_site_alerts):
        risk_warnings.append(
            {
                "code": "CROSS_MARKETPLACE_LIVE_PRICE_DIVERGENCE",
                "reason": "Proposed price diverges from linked marketplace live price; verify FX-landed Featured Offer parity.",
            }
        )

    status = "blocked" if blockers else ("warning" if risk_warnings else "validated")
    return {
        "model": "amazon_buy_box_fair_pricing_guard",
        "status": status,
        "proposed_price": exact(proposed),
        "fair_pricing_ceiling": exact(fair_pricing_ceiling) if fair_pricing_ceiling is not None else None,
        "buy_box_suppression_risk": buy_box_suppression_risk,
        "policy_evidence_verified": bool(policy_source_ref),
        "cross_site_alerts": cross_site_alerts,
        "risk_warnings": risk_warnings,
        "blockers": blockers,
    }


ACTIONS = {
    "temu_shein_supply_floor": temu_shein_supply_floor,
    "amazon_buy_box_guard": amazon_buy_box_and_fair_pricing_guard,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        print(json.dumps(ACTIONS[args.action](payload), ensure_ascii=False, indent=2))
    except (OSError, json.JSONDecodeError, PPFCError, ValueError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
