#!/usr/bin/env python3
"""Tests for scalable portfolio optimization, dynamic ad saturation, and streaming calibration."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel_path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


portfolio_selector = _load("category-investment-decision/scripts/portfolio_selector.py", "portfolio_selector_mod")
allocate_budget = _load("advertising-analysis-measurement-optimization/scripts/allocate_budget.py", "allocate_budget_mod")
batch_engine = _load("scripts/batch_calibration_engine.py", "batch_calibration_engine_mod")


class BatchScalingKernelTests(unittest.TestCase):
    def test_portfolio_selector_handles_1500_candidates_beyond_legacy_60_cap(self):
        candidates = [
            {
                "id": f"SKU-{i:04d}",
                "name": f"Product {i}",
                "score": 60 + (i % 40),
                "confidence": ["high", "medium", "low"][i % 3],
                "investment": 5000 + (i % 5) * 1000,
                "operational_load": 1 + (i % 3),
                "category": f"cat-{i % 8}",
                "platform": f"plat-{i % 4}",
                "supplier": f"sup-{i % 10}",
                "redline": (i % 17 == 0),
            }
            for i in range(1500)
        ]
        payload = {
            "constraints": {
                "desired_items": 10,
                "budget": 75000,
                "max_operational_load": 25,
                "max_per_category": 3,
                "max_per_platform": 4,
            },
            "candidates": candidates,
        }
        result = portfolio_selector.select(payload)
        self.assertEqual(result["solver_mode"], "scalable_beam_local_search")
        self.assertEqual(result["selected_count"], 10)
        self.assertLessEqual(result["total_investment"], 75000)
        self.assertLessEqual(result["total_operational_load"], 25)
        self.assertTrue(all(not item.get("redline", False) for item in result["selected"]))

    def test_allocate_budget_saturation_and_cannibalization_shifts_spend(self):
        payload = {
            "budget": 400,
            "candidates": [
                {
                    "id": "broad_a",
                    "step": 50,
                    "max_budget": 300,
                    "marginal_contribution_per_currency": 0.60,
                    "diminishing_decay": 2.0,
                },
                {
                    "id": "exact_b",
                    "step": 50,
                    "max_budget": 300,
                    "marginal_contribution_per_currency": 0.55,
                    "diminishing_decay": 0.5,
                },
                {
                    "id": "overlap_c",
                    "step": 50,
                    "max_budget": 300,
                    "marginal_contribution_per_currency": 0.50,
                    "diminishing_decay": 0.1,
                },
            ],
            "cannibalization_pairs": [
                {"campaigns": ["broad_a", "overlap_c"], "overlap_penalty": 0.35}
            ],
        }
        result = allocate_budget.allocate(payload)
        self.assertEqual(result["allocation_mode"], "dynamic_saturation_cannibalization")
        allocs = {row["id"]: row["allocated"] for row in result["allocations"]}
        # Saturation + cannibalization prevents greedy winner-take-all on broad_a
        self.assertLess(allocs["broad_a"], 300)
        self.assertGreater(allocs["exact_b"], 0)
        self.assertAlmostEqual(sum(allocs.values()), 400.0)

    def test_streaming_batch_calibration_aggregates_100k_orders(self):
        def order_stream():
            for i in range(100000):
                yield {
                    "platform": "Amazon" if i % 2 == 0 else "TikTok Shop",
                    "country": "US",
                    "parent_asin": f"P-{i % 10}",
                    "currency": "USD",
                    "maturity": "mature" if i % 5 != 0 else "immature",
                    "units": "1",
                    "gross_revenue": "50.00",
                    "discount": "5.00",
                    "refund": "2.00",
                    "tax": "3.00",
                    "cogs": "15.00",
                    "fulfillment": "5.00",
                    "platform_fee": "6.00",
                    "ad_spend": "4.00",
                    "fx_slippage": "-0.50",
                }

        res = batch_engine.aggregate_records(order_stream())
        self.assertEqual(res["row_count"], 100000)
        self.assertEqual(res["group_count"], 10)
        first = res["groups"][0]
        self.assertEqual(first["orders"], 10000)
        # Per order: net = 50 - 5 - 2 - 3 = 40; pre_ad = 40 - 15 - 5 - 6 - 0.5 = 13.5; post_ad = 9.5
        self.assertEqual(first["net_revenue"], "400000")
        self.assertEqual(first["post_ad_contribution"], "95000")


if __name__ == "__main__":
    unittest.main()
