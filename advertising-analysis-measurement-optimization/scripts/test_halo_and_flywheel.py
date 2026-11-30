#!/usr/bin/env python3
"""Tests for parent-child halo attribution ledger, organic flywheel diagnostics, and learning floor guard."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

AAMO_SCRIPTS = Path(__file__).resolve().parent
PLCO_SCRIPTS = AAMO_SCRIPTS.parents[1] / "platform-store-listing-conversion/scripts"
sys.path.insert(0, str(AAMO_SCRIPTS))
sys.path.insert(0, str(PLCO_SCRIPTS))

import ad_economics  # noqa: E402
import estimate_media_response  # noqa: E402
import evaluate_variant_structure  # noqa: E402
import mature_profit  # noqa: E402


class HaloAndFlywheelTests(unittest.TestCase):
    def test_parent_halo_ledger_identifies_loss_leader_supporting_profitable_parent(self):
        rows = [
            {
                "order_id": "O1",
                "currency": "USD",
                "maturity": "mature",
                "parent_asin": "PARENT-1",
                "promoted_sku": "SKU-BLACK-LOSS-LEADER",
                "purchased_sku": "SKU-BLACK-LOSS-LEADER",
                "gross_revenue": "30",
                "discount": "0",
                "refund": "0",
                "chargeback": "0",
                "tax": "0",
                "cogs": "15",
                "fulfillment": "5",
                "platform_fee": "4",
                "service_cost": "1",
                "ad_spend": "10",  # post_ad = -5 on hero SKU
            },
            {
                "order_id": "O2",
                "currency": "USD",
                "maturity": "mature",
                "parent_asin": "PARENT-1",
                "promoted_sku": "SKU-BLACK-LOSS-LEADER",
                "purchased_sku": "SKU-GOLD-PROFIT",
                "gross_revenue": "80",
                "discount": "0",
                "refund": "0",
                "chargeback": "0",
                "tax": "0",
                "cogs": "25",
                "fulfillment": "6",
                "platform_fee": "12",
                "service_cost": "1",
                "ad_spend": "0",  # halo purchase post_ad = +36
            },
        ]
        res = mature_profit.restate(rows)
        ledger = res["parent_halo_ledger"]["PARENT-1"]
        self.assertTrue(ledger["parent_viable"])
        self.assertEqual(ledger["loss_leader_child_skus"], ["SKU-BLACK-LOSS-LEADER"])
        self.assertAlmostEqual(ledger["halo_sku_net_revenue"], 80.0)
        self.assertAlmostEqual(ledger["ad_contribution_profit"], 31.0)

    def test_parent_halo_ledger_charges_halo_row_ad_spend_to_promoted_sku(self):
        # Even if direct rows break slightly positive (+5), ad spend on halo rows promoted by HERO MUST
        # count against HERO so HERO cannot be whitewashed as profitable.
        rows = [
            {
                "order_id": "H-DIRECT",
                "currency": "USD",
                "maturity": "mature",
                "parent_asin": "PARENT-2",
                "promoted_sku": "SKU-HERO",
                "purchased_sku": "SKU-HERO",
                "gross_revenue": "25",
                "discount": "0",
                "refund": "0",
                "chargeback": "0",
                "tax": "0",
                "cogs": "10",
                "fulfillment": "5",
                "platform_fee": "4",
                "service_cost": "1",
                "ad_spend": "0",  # direct_pre_ad = +5
            },
            {
                "order_id": "H-HALO",
                "currency": "USD",
                "maturity": "mature",
                "parent_asin": "PARENT-2",
                "promoted_sku": "SKU-HERO",
                "purchased_sku": "SKU-PROFIT",
                "gross_revenue": "100",
                "discount": "0",
                "refund": "0",
                "chargeback": "0",
                "tax": "0",
                "cogs": "25",
                "fulfillment": "8",
                "platform_fee": "15",
                "service_cost": "2",
                "ad_spend": "20",  # promoted by SKU-HERO -> standalone post_ad on SKU-HERO = 5 - 20 = -15
            },
        ]
        res = mature_profit.restate(rows)
        ledger = res["parent_halo_ledger"]["PARENT-2"]
        self.assertIn("SKU-HERO", ledger["loss_leader_child_skus"])
        self.assertNotIn("SKU-PROFIT", ledger["loss_leader_child_skus"])
        self.assertAlmostEqual(ledger["promoted_sku_ledger"]["SKU-HERO"]["ad_spend"], 20.0)
        self.assertAlmostEqual(ledger["promoted_sku_ledger"]["SKU-HERO"]["standalone_post_ad"], -15.0)

    def test_variant_structure_flags_stockout_hero_variant_and_unjustified_negative_margin(self):
        res = evaluate_variant_structure.evaluate(
            {
                "product_identity": "PROD-1",
                "variants": [
                    {
                        "variant_id": "V-HERO",
                        "product_identity": "PROD-1",
                        "attributes": {"color": "black"},
                        "inventory": 0,
                        "variant_role": "hero_traffic",
                        "unit_contribution": -2.0,
                    },
                    {
                        "variant_id": "V-STD",
                        "product_identity": "PROD-1",
                        "attributes": {"color": "white"},
                        "inventory": 50,
                        "variant_role": "core_profit",
                        "unit_contribution": -1.0,
                    },
                ],
            }
        )
        self.assertEqual(res["status"], "fail")
        issues = {item["issue"] for item in res["issues"]}
        self.assertIn("hero_variant_stockout_drag", issues)
        self.assertIn("unjustified_negative_margin_variant", issues)

    def test_media_response_detects_directional_organic_flywheel_without_causal_claim(self):
        spend = [10, 20, 30, 40, 50, 60, 60, 60, 60, 60, 60, 60]
        paid = [25, 45, 62, 76, 88, 98, 100, 101, 102, 103, 103, 104]
        organic = [5, 10, 18, 28, 40, 58, 82, 110, 140, 175, 210, 250]
        res = estimate_media_response.fit(
            {"spend": spend, "outcome": paid, "organic_outcome": organic, "flywheel_lag": 1}
        )
        fly = res["flywheel_diagnostics"]
        self.assertGreater(fly["organic_flywheel_slope"], 0)
        self.assertEqual(fly["flywheel_status"], "directional_flywheel_signal")
        self.assertFalse(fly["causal_claim_allowed"])

    def test_automated_campaign_learning_floor_guard(self):
        res = ad_economics.calculate(
            {
                "mode": "cpa",
                "revenue": 1000,
                "pre_ad_cm_rate": 0.4,
                "actions": 20,
                "cpa": 15,
                "learning_conversion_floor": 50,
                "observed_weekly_conversions": 20,
            }
        )
        guard = res["automation_learning_guard"]
        self.assertEqual(guard["learning_status"], "learning_starved")
        self.assertAlmostEqual(guard["sufficiency_ratio"], 0.4)


if __name__ == "__main__":
    unittest.main()
