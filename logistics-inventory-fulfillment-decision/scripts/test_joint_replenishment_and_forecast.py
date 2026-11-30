#!/usr/bin/env python3
"""Tests for LIFD stockout-censored imputation, seasonal decomposition, joint LT×Demand ROP, and 2-echelon 3PL→FBA routing."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIFD_SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(LIFD_SCRIPTS))

import demand_forecast  # noqa: E402
import multi_warehouse_flow  # noqa: E402
import replenishment  # noqa: E402


class JointReplenishmentAndForecastTests(unittest.TestCase):
    def test_stockout_censored_imputation_and_seasonality_preserve_baseline(self):
        # History has 2 stockout periods at 0; clean periods average ~20.0 (after deseasonalizing)
        res = demand_forecast.run(
            {
                "history": [20, 20, 0, 0, 20, 40, 20],
                "stockout_flags": [False, False, True, True, False, False, False],
                "seasonality_indices": [1.0, 1.0, 1.0, 1.0, 1.0, 2.0, 1.0],
                "future_seasonality_indices": [1.5, 0.8],
                "post_promo_hangover_factor": 0.9,
                "horizon": 2,
                "window": 4,
            }
        )
        self.assertEqual(res["imputed_stockout_periods"], 2)
        self.assertGreater(res["point_forecast"], res["unadjusted_point_forecast"])
        # Deseasonalized baseline is 20 -> p1 = 20 * 1.5 * 0.9 = 27.0, p2 = 20 * 0.8 = 16.0
        self.assertAlmostEqual(res["forecast"][0], 27.0)
        self.assertAlmostEqual(res["forecast"][1], 16.0)

    def test_empty_timeline_fails_closed_and_imputation_cannot_explode_on_missing_sessions(self):
        # Empty timeline MUST NOT pass continuity check (fail-closed).
        no_timeline = replenishment.run(
            {
                "expected_protection_demand": 80,
                "target_demand_quantile": 100,
                "target_inventory_position": 120,
                "current_inventory_position": 80,
                "opening_available": 100,
            }
        )
        self.assertEqual(no_timeline["decision"], "blocked")
        self.assertEqual(no_timeline["continuity"], "blocked_missing_timeline")

        # Zero clean sessions + high stockout-period sessions must never mix per-period and per-session rates.
        safe_imp = demand_forecast.run(
            {
                "history": [20, 20, 0, 20, 20],
                "stockout_flags": [False, False, True, False, False],
                "traffic_sessions": [0, 0, 1000, 0, 0],
                "horizon": 1,
                "window": 3,
            }
        )
        self.assertAlmostEqual(safe_imp["point_forecast"], 20.0)

        # Tiny near-zero seasonality divisor must be rejected.
        with self.assertRaises(ValueError):
            demand_forecast.run(
                {
                    "history": [20, 20, 0, 20, 20],
                    "stockout_flags": [False, False, True, False, False],
                    "seasonality_indices": [0.001, 1.0, 1.0, 1.0, 1.0],
                    "horizon": 1,
                }
            )

        # Caller-supplied matching forecast cannot fake 0 WAPE on model metrics.
        eval_res = demand_forecast.run(
            {
                "history": [10, 10, 10, 10, 10],
                "window": 3,
                "horizon": 2,
                "actual": [20, 20],
                "forecast": [20, 20],
            }
        )
        self.assertGreater(eval_res["metrics"]["wape"], 0.4)
        self.assertEqual(eval_res["metrics"]["evaluation_source"], "model_forecast_vs_actual")
        self.assertTrue(eval_res["caller_forecast_metrics"]["self_supplied_not_model_backtest"])

    def test_joint_lead_time_demand_convolution_increases_rop_with_tail_correlation(self):
        base = {
            "lead_time_samples": [15, 18, 20, 22, 45],
            "daily_demand_samples": [8, 10, 12, 15, 30],
            "target_service_level": 0.95,
            "current_inventory_position": 200,
            "opening_available": 100,
            "case_pack": 10,
            "moq": 50,
        }
        indep = replenishment.run({**base, "peak_demand_correlation": 0.0})
        corr = replenishment.run({**base, "peak_demand_correlation": 0.8})
        self.assertIn("joint_lead_time_demand", indep)
        self.assertGreater(corr["joint_lead_time_demand"]["joint_rop"], indep["joint_lead_time_demand"]["joint_rop"])
        self.assertGreater(corr["final_order_qty"], 0)

    def test_two_echelon_3pl_buffer_beats_high_placement_fee_direct_fba(self):
        # Direct Factory->FBA has unit_cost=2.0 + placement_fee=1.2 = 3.2/unit
        # Two-echelon Factory->3PL (1.5) + 3PL handling (0.3) + 3PL->FBA (0.7) = 2.5/unit
        res = multi_warehouse_flow.run(
            {
                "warehouses": [{"id": "CN-SZ", "capacity": 1000}],
                "intermediate_hubs": [{"id": "US-3PL-LA", "capacity": 600, "handling_cost": 0.3}],
                "destinations": [{"id": "FBA-ONT8", "demand": 800}],
                "arcs": [
                    {"warehouse": "CN-SZ", "destination": "FBA-ONT8", "capacity": 1000, "unit_cost": 2.0, "placement_fee": 1.2, "compliance_pass": True}
                ],
                "warehouse_to_hub_arcs": [
                    {"warehouse": "CN-SZ", "hub": "US-3PL-LA", "capacity": 1000, "unit_cost": 1.5, "compliance_pass": True}
                ],
                "hub_to_destination_arcs": [
                    {"hub": "US-3PL-LA", "destination": "FBA-ONT8", "capacity": 1000, "unit_cost": 0.7, "placement_fee": 0.0, "compliance_pass": True}
                ],
                "container_cube_cbm": 68.0,
                "unit_cube_cbm": 0.085,
            }
        )
        self.assertEqual(res["decision"], "pass")
        # 600 units via 3PL @ 2.5 = 1500; remaining 200 units direct @ 3.2 = 640 => 2140 total
        self.assertAlmostEqual(res["total_cost"], 2140.0)
        self.assertEqual(res["container_loading"]["containers_needed"], 1)
        self.assertAlmostEqual(res["container_loading"]["container_utilization"], 1.0)


if __name__ == "__main__":
    unittest.main()
