#!/usr/bin/env python3
"""Tests for the CIDM rigor gate (stricter-on-top-of-ERDG validator)."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("validate_decision_rigor.py")
CIDM = "category-investment-decision"
VLB = "video-link-breakdown"


def base_payload() -> dict:
    return {
        "erdg_contract": "ERDG-CONTRACT-2026.07",
        "mode": "multi",
        "decision_type": "investment",
        "decision_owner": CIDM,
        "participating_skills": [CIDM, VLB],
        "runtime_versions": {CIDM: "CIDM-2026.07", VLB: "VLB-2026.07"},
        "participant_results": {CIDM: {"status": "contributed"}, VLB: {"status": "contributed"}},
        "professional_core": {
            "object_boundary": "US Amazon indoor electronic pet fountain, LC-2",
            "conclusion": "Only content testing is authorized before gates pass.",
            "evidence_summary": ["E1", "E2"],
            "counterevidence": ["Single-video evidence cannot prove repeatability."],
            "commercial_constraints": ["Complete fulfillment cost is required."],
            "risks_and_redlines": ["FTO remains unresolved."],
            "actions": ["Run target-product content test."],
            "success_conditions": ["Pass pre-registered content and profit gates."],
            "stop_conditions": ["Stop if compliance or contribution gate fails."],
            "limitations_and_missing_data": ["No target-product conversion data."],
        },
        "objects": [{
            "canonical_id": "pet-fountain-us-amazon",
            "country": "US", "platform": "Amazon", "category": "pet-water-fountain",
            "subtype": "indoor-electronic", "price_band": "40-60 USD", "lifecycle": "LC-2",
        }],
        "evidence": [
            {"id": "E1", "source_skill": CIDM, "evidence_type": "official_page", "source_ref": "s1", "observed_at": "2026-07-15", "fingerprint": "fp-1"},
            {"id": "E2", "source_skill": VLB, "evidence_type": "video_metadata", "source_ref": "s2", "observed_at": "2026-07-15", "fingerprint": "fp-2"},
            {"id": "E3", "source_skill": CIDM, "evidence_type": "review_sample", "source_ref": "s3", "observed_at": "2026-07-15", "fingerprint": "fp-3", "evidence_class": "observed"},
        ],
        "claims": [{
            "id": "C1", "producer_skill": VLB, "claim_domain": "content", "state": "proposed",
            "object_id": "pet-fountain-us-amazon", "evidence_ids": ["E2"],
            "allowed_uses": ["content_test_design"],
            "forbidden_uses": ["confirmed_profit", "final_investment_decision"],
            "effective_now": False,
        }],
        "gate_verdicts": [
            {"gate": "market_size", "verdict": "pass", "numeric_basis": "monthly search 12k, 3 stable keyword clusters", "evidence_ids": ["E1"]},
            {"gate": "entry_feasibility", "verdict": "inconclusive", "missing_data": "top-10 review counts not sampled", "evidence_ids": ["E1"]},
            {"gate": "profitability", "verdict": "inconclusive", "missing_data": "no supplier quote", "evidence_ids": ["E1"]},
            {"gate": "compliance_ip", "verdict": "inconclusive", "missing_data": "FTO search pending", "evidence_ids": ["E1"]},
            {"gate": "wedge", "verdict": "inconclusive", "missing_data": "VOC coding pending", "evidence_ids": ["E2"]},
        ],
        "calculations": [
            {"id": "score", "calculator": "score_model", "input_hash": "in-1", "output_hash": "out-1", "status": "complete"},
            {"id": "profit", "calculator": "profit_model.py", "input_hash": "in-2", "output_hash": "out-2", "status": "complete"},
        ],
        "required_calculation_ids": ["score", "profit"],
        "unresolved_redlines": [],
        "adjustments": [
            {"id": "A1", "proposer_skill": VLB, "target_skill": CIDM, "target_dimension": "content_communication",
             "status": "proposed", "original_score": 7, "proposed_score": 8, "trigger_anchor": "达人/联盟适配度",
             "evidence_ids": ["E2"], "transferability": "similar_product", "effective_now": False, "crosses_threshold": False},
            {"id": "A2", "proposer_skill": CIDM, "target_skill": CIDM, "target_dimension": "market_demand",
             "status": "proposed", "original_score": 6, "proposed_score": 5, "trigger_anchor": "证据强度修正",
             "evidence_ids": ["E3"], "counterexample_evidence_ids": ["E3"],
             "transferability": "same_product", "effective_now": False, "crosses_threshold": False},
        ],
    }


def run(payload: dict) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "contract.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return subprocess.run([sys.executable, "-B", str(SCRIPT), str(path)], capture_output=True, text=True)


class RigorGateTests(unittest.TestCase):
    def test_valid_payload_passes(self):
        result = run(base_payload())
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_gate_verdicts_is_blocked(self):
        payload = base_payload()
        payload.pop("gate_verdicts")
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("gate_verdicts", result.stderr)

    def test_missing_one_gate_is_blocked(self):
        payload = base_payload()
        payload["gate_verdicts"] = payload["gate_verdicts"][:-1]
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("wedge", result.stderr)

    def test_pass_without_numeric_basis_is_blocked(self):
        payload = base_payload()
        payload["gate_verdicts"][0]["numeric_basis"] = "   "
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("numeric_basis", result.stderr)

    def test_inconclusive_without_missing_data_is_blocked(self):
        payload = base_payload()
        payload["gate_verdicts"][1].pop("missing_data")
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing_data", result.stderr)

    def test_validated_claim_without_evidence_is_blocked(self):
        payload = base_payload()
        payload["claims"][0]["state"] = "validated"
        payload["claims"][0]["evidence_ids"] = []
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("validated", result.stderr)

    def test_single_dimension_delta_over_one_is_blocked(self):
        payload = base_payload()
        payload["adjustments"][0]["proposed_score"] = 9
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("单维净修正", result.stderr)

    def test_total_delta_over_two_is_blocked(self):
        payload = base_payload()
        for index, (old, new) in enumerate([(7, 8), (7, 8), (7, 8)]):
            payload["adjustments"].append({
                "id": f"B{index}", "proposer_skill": VLB, "target_skill": CIDM,
                "target_dimension": f"dim_{index}", "status": "proposed",
                "original_score": old, "proposed_score": new, "trigger_anchor": "达人/联盟适配度",
                "evidence_ids": ["E2"], "transferability": "same_product",
                "effective_now": False, "crosses_threshold": False,
            })
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("合计", result.stderr)

    def test_downward_adjustment_requires_counterexample(self):
        payload = base_payload()
        payload["adjustments"][1].pop("counterexample_evidence_ids")
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("counterexample_evidence_ids", result.stderr)

    def test_adjustment_requires_trigger_anchor(self):
        payload = base_payload()
        payload["adjustments"][0].pop("trigger_anchor")
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("trigger_anchor", result.stderr)

    def test_unknown_counterexample_evidence_is_blocked(self):
        payload = base_payload()
        payload["adjustments"][1]["counterexample_evidence_ids"] = ["E404"]
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("E404", result.stderr)

    def test_ergd_contract_errors_still_propagate(self):
        payload = base_payload()
        payload["erdg_contract"] = "ERDG-CONTRACT-1999.01"
        result = run(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("erdg_contract", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)