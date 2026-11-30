#!/usr/bin/env python3
"""Tests for creator sample-burn/decay pulse handoff and platform pricing game models."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "creator-affiliate-partnership-management/scripts"))
sys.path.insert(0, str(ROOT / "pricing-profit-finance-cashflow-decision/scripts"))

import evaluate_platform_pricing_games as games  # noqa: E402
import reverse_funnel  # noqa: E402


class CreatorPulseAndPlatformGameTests(unittest.TestCase):
    def test_creator_sample_burn_and_exponential_decay_demand_pulse(self):
        res = reverse_funnel.calculate(
            {
                "target_deliveries": 20,
                "stages": [
                    {"name": "outreach_replied", "rate": 0.25},
                    {"name": "sample_shipped", "rate": 0.50},
                    {"name": "video_posted", "rate": 0.40},
                ],
                "sample_stage_name": "sample_shipped",
                "unit_sample_landed_cost": 12.0,
                "viral_hit_rate": 0.10,
                "viral_peak_daily_units": 50.0,
                "content_half_life_days": 7.0,
                "horizon_days": 14,
            }
        )
        # 20 / 0.4 = 50 samples shipped -> 50 * $12 = $600 burn -> $30/posted video
        pulse = res["sample_burn_and_pulse"]
        self.assertEqual(pulse["sample_units_required"], 50)
        self.assertAlmostEqual(pulse["total_sample_burn_cost"], 600.0)
        self.assertAlmostEqual(pulse["effective_sample_cost_per_delivery"], 30.0)
        self.assertEqual(pulse["handoff_status"], "proposed")
        # Day 0 = 2 * 50 = 100 units; Day 7 = half-life = 50 units
        self.assertAlmostEqual(pulse["daily_proposed_demand_pulse"][0], 100.0)
        self.assertAlmostEqual(pulse["daily_proposed_demand_pulse"][7], 50.0)

    def test_temu_shein_supply_floor_rejects_unprofitable_high_approval_quote(self):
        res = games.temu_shein_supply_floor(
            {
                "unit_cogs": "8.00",
                "origin_handling_per_unit": "0.50",
                "return_penalty_rate": "0.05",
                "return_penalty_per_unit": "4.00",
                "quality_fine_rate": "0.02",
                "capital_lockup_cost_rate": "0.03",
                "min_acceptable_margin_rate": "0.10",
                "expected_volume_units": "1000",
                "candidate_quotes": [
                    {"supply_price": "9.00", "approval_probability": "0.95"},
                    {"supply_price": "10.50", "approval_probability": "0.70"},
                    {"supply_price": "12.00", "approval_probability": "0.25"},
                ],
            }
        )
        # All-in cost around 8 + 0.5 + 0.2 + 0.24 + ~0.2 = ~9.14 -> 9.00 is below cost/margin floor!
        self.assertEqual(res["status"], "validated")
        self.assertEqual(res["evaluated_quotes"][0]["decision"], "walk_away_reject")
        self.assertEqual(res["minimum_viable_supply_price"], "10.5")
        self.assertEqual(res["recommended_quote"]["supply_price"], "10.5")

    def test_amazon_buy_box_and_cross_site_parity_guard_evidence_and_warnings(self):
        # Without verified policy_source_ref, fair pricing premium downgrades to warning rather than inventing a 5% block.
        advisory = games.amazon_buy_box_and_fair_pricing_guard(
            {
                "proposed_price": "24.00",
                "external_reference_price": "22.00",
                "linked_marketplaces": [
                    {
                        "marketplace": "CA",
                        "current_price_in_reporting_currency": "26.00",
                        "min_profitable_price_in_reporting_currency": "20.00",
                    }
                ],
            }
        )
        self.assertEqual(advisory["status"], "warning")
        self.assertEqual(advisory["blockers"], [])
        self.assertIsNone(advisory["fair_pricing_ceiling"])
        self.assertTrue(any(w["code"] == "BUY_BOX_OR_FAIR_PRICING_PREMIUM_ADVISORY" for w in advisory["risk_warnings"]))
        self.assertTrue(any(a["issue"] == "cross_site_parity_undercuts_site_price" for a in advisory["cross_site_alerts"]))

        # Verified policy_source_ref + floor breach produces deterministic blockers.
        blocked = games.amazon_buy_box_and_fair_pricing_guard(
            {
                "proposed_price": "24.00",
                "external_reference_price": "22.00",
                "fair_pricing_tolerance_rate": "0.05",
                "policy_source_ref": "AMZ-US-BUYBOX-PARITY-2026Q4",
                "linked_marketplaces": [
                    {
                        "marketplace": "CA",
                        "current_price_in_reporting_currency": "26.00",
                        "min_profitable_price_in_reporting_currency": "25.00",
                    }
                ],
            }
        )
        self.assertEqual(blocked["status"], "blocked")
        self.assertIn("BUY_BOX_OR_FAIR_PRICING_SUPPRESSION_RISK", blocked["blockers"])
        self.assertIn("CROSS_MARKETPLACE_PRICE_EROSION", blocked["blockers"])


if __name__ == "__main__":
    unittest.main()
