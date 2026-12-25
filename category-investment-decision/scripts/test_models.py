#!/usr/bin/env python3
"""Regression tests for deterministic models and core skill invariants."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_DIR / "scripts"


def run_script(name, *args, env=None):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *map(str, args)],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


class ProfitModelTests(unittest.TestCase):
    def test_zero_and_negative_price_are_rejected(self):
        for price in (0, -1, "nan", "inf"): self.assertNotEqual(run_script("profit_model.py", "--price", price).returncode, 0)

    def test_known_unit_economics(self):
        result = run_script(
            "profit_model.py", "--price", 100, "--product", 20,
            "--commission-rate", 0.1, "--ad-rate", 0.2,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["net_profit"], 50.0)
        self.assertEqual(data["net_margin_pct"], 50.0)
        self.assertEqual(data["break_even_ad_rate_pct"], 70.0)
        self.assertEqual(data["contribution_margin_per_unit"], 70.0)

    def test_rejects_invalid_rate(self):
        result = run_script("profit_model.py", "--price", 10, "--ad-rate", 1.1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("rates must be between 0 and 1", result.stderr)

    def test_batch_break_even_from_inline_and_json_costs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixed.json"
            path.write_text(json.dumps({"sample": 60, "creative": 40}), encoding="utf-8")
            result = run_script(
                "profit_model.py", "--price", 100, "--product", 20,
                "--commission-rate", 0.1, "--batch-fixed-costs", 110,
                "--batch-fixed-costs-json", path,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["batch_fixed_costs"], 210.0)
        self.assertEqual(data["break_even_units"], 3)
        self.assertEqual(data["break_even_revenue"], 300.0)

    def test_batch_break_even_flags_negative_contribution(self):
        result = run_script(
            "profit_model.py", "--price", 10, "--product", 20,
            "--batch-fixed-costs", 100,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertIsNone(data["break_even_units"])
        self.assertEqual(data["batch_break_even_status"], "not_viable_under_current_assumptions")


class ScoreEngineTests(unittest.TestCase):
    def payload(self, value=8, **extra):
        result={"scores":{key:value for key in ("market_demand","competitive_entry","profit_space","content_communication","supply_control","risk_control","opportunity_window")}}
        result.update(extra); return result

    def run_payload(self,payload):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"score.json"; path.write_text(json.dumps(payload),encoding="utf-8"); return run_script("score_engine.py",path)

    def test_clean_pass_and_threshold_bands(self):
        for value,band in ((8,"建议进入"),(6.5,"谨慎小测"),(5,"仅观察/内容测款"),(4.99,"不建议进入")):
            data=json.loads(self.run_payload(self.payload(value)).stdout); self.assertEqual(data["decision_band"],band)

    def test_multiple_caps_and_redlines_are_deterministic(self):
        data=json.loads(self.run_payload(self.payload(9,sensitivity_caps={"profit_space":6,"risk_control":4},hard_redlines=["ip","loss","ip"])).stdout)
        self.assertEqual(data["applied_caps"],{"profit_space":6.0,"risk_control":4.0}); self.assertEqual(data["hard_redlines"],["ip","loss"]); self.assertEqual(data["decision_band"],"不建议进入")

    def test_missing_nonfinite_boolean_cap_and_bad_redline_fail_closed(self):
        cases=[{"scores":{}},self.payload("nan"),self.payload(8,sensitivity_caps={"profit_space":True}),self.payload(8,hard_redlines=[""])]
        for payload in cases: self.assertNotEqual(self.run_payload(payload).returncode,0)
    def test_weighting_caps_and_redline_are_deterministic(self):
        payload = {"scores": {key: 8 for key in (
            "market_demand", "competitive_entry", "profit_space", "content_communication",
            "supply_control", "risk_control", "opportunity_window")},
            "sensitivity_caps": {"profit_space": 6}, "hard_redlines": ["regulatory_block"]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "score.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = run_script("score_engine.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["weighted_score"], 76.0)
        self.assertEqual(data["decision_status"], "Blocked")
        self.assertEqual(data["weight_total"], 100)


class ReverseFunnelTests(unittest.TestCase):
    @staticmethod
    def payload(**overrides):
        base = {
            "price": 40,
            "fixed_costs": {"sample": 100, "creative": 80},
            "variable_costs": {"product": 8, "logistics": 5},
            "rates": {"platform_commission": 0.06, "creator_commission": 0.1, "payment": 0.02},
            "funnel": {"ctr": 0.02, "cvr": 0.025, "actual_impressions": 50000},
        }
        base.update(overrides)
        return base

    def run_payload(self, mode, payload):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reverse.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = run_script("reverse_funnel.py", mode, path)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_standard_reverse_funnel(self):
        data = self.run_payload("standard", self.payload())
        self.assertEqual(data["contribution_margin_per_unit"], 19.8)
        self.assertEqual(data["break_even_units"], 10)
        self.assertEqual(data["minimum_clicks"], 400)
        self.assertEqual(data["minimum_impressions"], 20000)
        self.assertEqual(data["decision_hint"], "CONTINUE")

    def test_creator_mode_outputs_per_creator_gate(self):
        payload = self.payload(
            fixed_costs={},
            sample_cost_per_creator=15,
            collaboration_fee_per_creator=0,
            creative_cost_per_creator=20,
            base_ads_per_creator=10,
            creator_count=4,
        )
        data = self.run_payload("creator", payload)
        self.assertEqual(data["per_creator_fixed_costs"], 45.0)
        self.assertEqual(data["portfolio_fixed_costs"], 180.0)
        self.assertEqual(data["break_even_units_per_creator"], 3)
        self.assertEqual(data["minimum_impressions_per_creator"], 6000)

    def test_rejects_zero_ctr(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reverse.json"
            path.write_text(json.dumps(self.payload(funnel={"ctr": 0, "cvr": 0.02})), encoding="utf-8")
            result = run_script("reverse_funnel.py", "standard", path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("funnel.ctr must be positive", result.stderr)

    def test_negative_contribution_stops(self):
        data = self.run_payload("standard", self.payload(price=10))
        self.assertIsNone(data["break_even_units"])
        self.assertEqual(data["decision_hint"], "STOP")


class PortfolioBreakEvenTests(unittest.TestCase):
    def evaluate(self, payload):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "portfolio.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = run_script("portfolio_break_even.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_minimum_success_rate_and_budget(self):
        data = self.evaluate({
            "test_count": 15,
            "cost_per_test": 625,
            "success_value": 90000,
            "expected_success_rate": 0.03,
            "budget": 10000,
        })
        self.assertEqual(data["minimum_success_rate"], 0.006944)
        self.assertEqual(data["budget_supported_tests"], 16)
        self.assertEqual(data["decision_hint"], "CONTINUE")
        self.assertGreater(data["expected_profit"], 0)

    def test_rejects_zero_success_value(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "portfolio.json"
            path.write_text(json.dumps({"cost_per_test": 100, "success_value": 0}), encoding="utf-8")
            result = run_script("portfolio_break_even.py", path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("success_value must be positive", result.stderr)


class PortfolioTests(unittest.TestCase):
    def test_constraints_and_redline(self):
        payload = {
            "constraints": {
                "desired_items": 3, "budget": 45000,
                "max_operational_load": 10, "max_per_category": 2,
                "max_per_platform": 2,
            },
            "candidates": [
                {"id": "A", "name": "A", "score": 78, "confidence": "high", "investment": 12000, "operational_load": 3, "category": "beauty", "platform": "amazon", "supplier": "S1", "redline": False},
                {"id": "B", "name": "B", "score": 82, "confidence": "medium", "investment": 20000, "operational_load": 4, "category": "home", "platform": "amazon", "supplier": "S2", "redline": False},
                {"id": "C", "name": "C", "score": 74, "confidence": "high", "investment": 10000, "operational_load": 2, "category": "pet", "platform": "tiktok", "supplier": "S3", "redline": False},
                {"id": "D", "name": "D", "score": 80, "confidence": "low", "investment": 8000, "operational_load": 2, "category": "beauty", "platform": "tiktok", "supplier": "S4", "redline": False},
                {"id": "E", "name": "E", "score": 90, "confidence": "high", "investment": 9000, "operational_load": 2, "category": "electronics", "platform": "amazon", "supplier": "S5", "redline": True},
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = run_script("portfolio_selector.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual([item["id"] for item in data["selected"]], ["A", "B", "C"])
        self.assertEqual(data["excluded_redline"][0]["id"], "E")
        self.assertLessEqual(data["total_investment"], 45000)

    def test_preserves_low_score_budget_enabling_candidates_beyond_60_cap(self):
        # Regression: 250 high-score expensive candidates (investment=40000) + 2 low-score cheap candidates (investment=5000).
        # With budget=45000 and desired_items=2, a 2-item combo [HIGH, CHEAP] is feasible (40000+5000=45000).
        candidates = [
            {
                "id": f"HIGH-{i:03d}",
                "name": f"Expensive {i}",
                "score": 95 - (i % 5),
                "confidence": "high",
                "investment": 40000,
                "operational_load": 2,
                "category": f"cat-{i % 4}",
                "platform": "amazon",
                "supplier": f"S-{i % 5}",
                "redline": False,
            }
            for i in range(250)
        ] + [
            {
                "id": "LOW-CHEAP-1",
                "name": "Cheap Filler 1",
                "score": 35,
                "confidence": "medium",
                "investment": 5000,
                "operational_load": 1,
                "category": "cat-filler-1",
                "platform": "tiktok",
                "supplier": "S-FILLER-1",
                "redline": False,
            },
            {
                "id": "LOW-CHEAP-2",
                "name": "Cheap Filler 2",
                "score": 30,
                "confidence": "medium",
                "investment": 4000,
                "operational_load": 1,
                "category": "cat-filler-2",
                "platform": "tiktok",
                "supplier": "S-FILLER-2",
                "redline": False,
            },
        ]
        payload = {
            "constraints": {"desired_items": 2, "budget": 45000, "max_operational_load": 10},
            "candidates": candidates,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = run_script("portfolio_selector.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["selected_count"], 2)
        self.assertTrue(data["exact_count_feasible"])
        self.assertLessEqual(data["total_investment"], 45000)
        self.assertIn("LOW-CHEAP-1", {item["id"] for item in data["selected"]})

        # Second counterexample: budget=10000 forces picking BOTH cheap items instead of falling back to 1.
        payload["constraints"]["budget"] = 10000
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input2.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result2 = run_script("portfolio_selector.py", path)
        self.assertEqual(result2.returncode, 0, result2.stderr)
        data2 = json.loads(result2.stdout)
        self.assertEqual(data2["selected_count"], 2)
        self.assertEqual({item["id"] for item in data2["selected"]}, {"LOW-CHEAP-1", "LOW-CHEAP-2"})

    def test_321_candidate_tight_multi_constraint_finds_full_4_item_feasible_portfolio(self):
        # Adversarial 321-candidate case where 317 high-score candidates share saturated buckets/loads,
        # while 4 valid items satisfy desired_items=4 under budget=40000 and max_per_category=max_per_platform=1.
        candidates = [
            {
                "id": f"TRAP-{i:03d}",
                "name": f"Trap {i}",
                "score": 96 - (i % 10),
                "confidence": "high",
                "investment": 12000,
                "operational_load": 3,
                "category": "trap-cat",
                "platform": "amazon",
                "supplier": "S-TRAP",
                "redline": False,
            }
            for i in range(317)
        ] + [
            {
                "id": f"VALID-{j}",
                "name": f"Valid {j}",
                "score": 45 + j,
                "confidence": "medium",
                "investment": 9500,
                "operational_load": 2,
                "category": f"cat-{j}",
                "platform": f"plat-{j}",
                "supplier": f"S-{j}",
                "redline": False,
            }
            for j in range(4)
        ]
        payload = {
            "constraints": {
                "desired_items": 4,
                "budget": 40000,
                "max_operational_load": 9,
                "max_per_category": 1,
                "max_per_platform": 1,
                "max_per_supplier": 1,
            },
            "candidates": candidates,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input_321.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = run_script("portfolio_selector.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["selected_count"], 4)
        self.assertTrue(data["exact_count_feasible"])
        self.assertLessEqual(data["total_investment"], 40000)


class WorkspaceTests(unittest.TestCase):
    def test_marked_create_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "TMPDIR": tmp}
            created = run_script(
                "workspace_manager.py", "create", "--slug", "regression",
                "--task-id", "test-task", env=env,
            )
            self.assertEqual(created.returncode, 0, created.stderr)
            path = Path(json.loads(created.stdout)["path"])
            self.assertTrue((path / ".task-owner.json").is_file())
            cleaned = run_script(
                "workspace_manager.py", "cleanup", path,
                "--task-id", "test-task", env=env,
            )
            self.assertEqual(cleaned.returncode, 0, cleaned.stderr)
            self.assertFalse(path.exists())


class VocAnalyzerTests(unittest.TestCase):
    def test_deduplicates_and_aggregates_coded_records(self):
        records = [
            {"text": "Lid leaks", "source": "Amazon", "competitor": "A", "rating": 1, "sentiment": "negative", "themes": "leak|lid"},
            {"text": "  lid   leaks ", "source": "Reddit", "competitor": "A", "rating": 2, "sentiment": "negative", "themes": "leak"},
            {"text": "Hard to clean", "source": "Reddit", "competitor": "B", "rating": 2, "sentiment": "negative", "themes": ["cleaning"]},
            {"text": "", "source": "Amazon"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "voc.json"
            path.write_text(json.dumps(records), encoding="utf-8")
            result = run_script("analyze_voc.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["records"]["raw"], 4)
        self.assertEqual(data["records"]["unique_with_text"], 2)
        self.assertEqual(data["records"]["duplicates_or_reposts"], 1)
        self.assertEqual(data["records"]["missing_text"], 1)
        self.assertTrue(any("qualitative" in warning for warning in data["warnings"]))

    def test_flags_invalid_rating(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "voc.json"
            path.write_text(json.dumps([{"text": "Example", "rating": 8}]), encoding="utf-8")
            result = run_script("analyze_voc.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["distributions"]["ratings"]["invalid"], 1)


class ExperimentEvaluationTests(unittest.TestCase):
    @staticmethod
    def payload(**overrides):
        base = {
            "experiment": "test",
            "spend": 100,
            "revenue": 200,
            "counts": {"impressions": 1000, "clicks": 100, "landing_visits": 80, "leads": 16, "purchases": 4, "refunds": 0},
            "minimums": {"landing_visits": 50},
            "gates": [
                {"metric": "lead_rate", "operator": ">=", "threshold": 0.15, "kind": "primary"},
                {"metric": "refund_rate", "operator": "<=", "threshold": 0.1, "kind": "redline"},
            ],
        }
        base.update(overrides)
        return base

    def evaluate(self, payload):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiment.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = run_script("evaluate_experiment.py", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_continue_when_all_gates_pass(self):
        result = self.evaluate(self.payload())
        self.assertEqual(result["decision"], "CONTINUE")
        self.assertAlmostEqual(result["metrics"]["ctr"], 0.1)
        self.assertAlmostEqual(result["metrics"]["cac"], 25)

    def test_inconclusive_when_minimum_not_met(self):
        result = self.evaluate(self.payload(minimums={"landing_visits": 100}))
        self.assertEqual(result["decision"], "INCONCLUSIVE")

    def test_stop_when_redline_fails(self):
        changed = self.payload()
        changed["counts"]["refunds"] = 2
        self.assertEqual(self.evaluate(changed)["decision"], "STOP")

    def test_iterate_when_primary_fails(self):
        changed = self.payload()
        changed["gates"][0]["threshold"] = 0.3
        self.assertEqual(self.evaluate(changed)["decision"], "ITERATE")

    def test_rejects_impossible_funnel(self):
        changed = self.payload()
        changed["counts"]["refunds"] = 5
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiment.json"
            path.write_text(json.dumps(changed), encoding="utf-8")
            result = run_script("evaluate_experiment.py", path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refunds cannot exceed purchases", result.stderr)


class CoreInvariantTests(unittest.TestCase):
    def test_core_model_unchanged(self):
        # Rules live in SKILL.md + the L0 kernel/manual (full text migrated verbatim).
        text = "\n".join(
            (SKILL_DIR / rel).read_text(encoding="utf-8")
            for rel in (
                "SKILL.md",
                "references/kernel/decision-kernel.md",
                "references/kernel/operating-manual.md",
            )
        )
        weights = "市场需求 20、竞争可进入性 20、利润空间 20、内容传播 10、供应链可控性 10、风险可控性 10、机会窗口 10"
        self.assertIn(weights, text)
        self.assertEqual(sum(f"### STEP{index}：" in text for index in range(1, 9)), 8)
        for threshold in ("80-100", "65-79.9", "50-64.9", "<50"):
            self.assertIn(threshold, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
