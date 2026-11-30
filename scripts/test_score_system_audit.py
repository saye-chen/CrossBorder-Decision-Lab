#!/usr/bin/env python3
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "score_system_audit", ROOT / "scripts/score_system_audit.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(MODULE)

SHA = "a" * 64


def evidence(clean: bool) -> dict:
    return {
        "audited_commit": "f0ee438",
        "workspace_clean": clean,
        "security_release_scan": {"status": "PASS"},
        "change_impact": {"status": "PASS"},
        "checks": [
            {"id": "full-repository-audit", "status": "PASS"},
            {"id": "release-compliance", "status": "PASS"},
            {"id": "erdg-capacity", "status": "PASS"},
        ],
    }


def granular_evidence(clean: bool = True, **overrides: str) -> dict:
    statuses = {
        "diff-check": "PASS",
        "domain-architecture": "PASS",
        "system-release": "PASS",
        "domain-maturity": "PASS",
        "repo-structure": "PASS",
        "erdg-contracts": "PASS",
        "report-contracts": "PASS",
        "release-integrity": "PASS",
        "f01-release": "PASS",
        "f02-release": "PASS",
        "cross-skill-integration": "PASS",
        "joint-cross-domain": "PASS",
        "professional-depth": "PASS",
        "release-compliance": "PASS",
        "erdg-capacity": "PASS",
        "full-repository-audit": "PASS",
    }
    statuses.update(overrides)
    return {
        "audited_commit": "f0ee438",
        "workspace_clean": clean,
        "security_release_scan": {"status": "PASS"},
        "change_impact": {"status": "PASS"},
        "checks": [{"id": k, "status": v} for k, v in statuses.items()],
    }


def _sign_review(section: str, review: dict, ev: dict, priv: Ed25519PrivateKey, key_id: str) -> dict:
    signed = {**review, "signer_key_id": key_id}
    msg = MODULE.canonical_review_payload(section, signed, ev)
    sig_b64 = base64.b64encode(priv.sign(msg)).decode("ascii")
    return {**signed, "signature_b64": sig_b64}


class ScoreSystemAuditTest(unittest.TestCase):
    def test_dirty_worktree_is_capped_and_never_production_ready(self):
        result = MODULE.score(evidence(False))
        self.assertEqual((result["score"], result["grade"]), (84, "B"))
        self.assertEqual(result["hard_gates"]["G0_fixed_audit_object"], "PARTIAL_DIRTY_WORKTREE")
        self.assertFalse(result["production_ready"])

    def test_clean_worktree_does_not_fake_l4(self):
        result = MODULE.score(evidence(True))
        self.assertEqual(result["score"], 87)
        self.assertEqual(result["hard_gates"]["G5_l4_real_replay"], "CONTROLLED_EXTERNAL_GATE")
        self.assertEqual(result["dimensions"]["I_l4_real_world_validity"]["score"], 0)

    def test_granular_single_dimension_failure_does_not_zero_unrelated_dimensions(self):
        ev = granular_evidence(True, **{"joint-cross-domain": "FAIL", "full-repository-audit": "FAIL"})
        result = MODULE.score(ev)
        # Only F drops to 0 and E falls back to 0 (missing l3_auto_ok and full); A, C, D, G, H remain preserved.
        self.assertEqual(result["dimensions"]["A_architecture_governance"]["score"], 12)
        self.assertEqual(result["dimensions"]["C_l1_structure"]["score"], 8)
        self.assertEqual(result["dimensions"]["D_l2_contract_determinism"]["score"], 12)
        self.assertEqual(result["dimensions"]["F_cross_domain_sovereignty"]["score"], 0)
        self.assertGreater(result["score"], 40)

    def test_self_attestation_and_forged_json_cannot_unlock_external_points(self):
        ev = granular_evidence(True)
        ev["external_reviews"] = {
            "l3_independent_expert": {
                "status": "verified",
                "reviewer_id": "AI-Agent-007",
                "platform_method_evidence_verified": True,
                "review_sha256": SHA,
            },
            "license_privacy_owner": {
                "owner_review_status": "approved",
                "owner_id": "ext-legal-owner",
                "signoff_sha256": SHA,
            },
            "l4_assurance": {
                "system_status": "passed",
                "all_current_domains_passed": True,
                "minimum_authorized_replays_per_domain": 3,
                "independent_reviewer": "AI-Agent-007",
                "l4_registry_sha256": SHA,
            },
        }
        result = MODULE.score(ev)
        self.assertEqual(result["score"], 87)
        self.assertFalse(result["production_ready"])

    def test_signed_reviews_bound_to_passed_registries_unlock_90_and_100(self):
        priv = Ed25519PrivateKey.generate()
        pub_hex = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
        trusted_keys = {"ext-key-1": pub_hex}

        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            gov = repo_root / "governance"
            gov.mkdir(parents=True)
            maturity = gov / "domain-maturity-status.json"
            policy = gov / "release-compliance-policy.json"
            l4_reg = gov / "l4-external-assurance-registry.json"
            maturity.write_text(json.dumps({"domains": [{"name": "d1"}]}), encoding="utf-8")
            policy.write_text(json.dumps({"data_privacy": {"owner_review_status": "approved"}}), encoding="utf-8")
            l4_reg.write_text(
                json.dumps({"system_status": "passed", "domains": [{"domain": "d1", "status": "passed", "authorized_replays_completed": 3}]}),
                encoding="utf-8",
            )
            maturity_sha = hashlib.sha256(maturity.read_bytes()).hexdigest()
            policy_sha = hashlib.sha256(policy.read_bytes()).hexdigest()
            l4_sha = hashlib.sha256(l4_reg.read_bytes()).hexdigest()

            ev = granular_evidence(True)
            ev["external_reviews"] = {
                "l3_independent_expert": _sign_review(
                    "l3_independent_expert",
                    {
                        "status": "verified",
                        "reviewer_id": "ext-domain-expert-01",
                        "platform_method_evidence_verified": True,
                        "review_sha256": maturity_sha,
                    },
                    ev,
                    priv,
                    "ext-key-1",
                ),
                "license_privacy_owner": _sign_review(
                    "license_privacy_owner",
                    {
                        "owner_review_status": "approved",
                        "owner_id": "accountable-legal-owner",
                        "signoff_sha256": policy_sha,
                    },
                    ev,
                    priv,
                    "ext-key-1",
                ),
            }
            r90 = MODULE.score(ev, repo_root=repo_root, trusted_keys=trusted_keys)
            self.assertEqual((r90["score"], r90["grade"]), (90, "A"))
            self.assertFalse(r90["production_ready"])

            # Unsigned or AI-agent or tampered L4 must be rejected even when registry passed.
            ev["external_reviews"]["l4_assurance"] = _sign_review(
                "l4_assurance",
                {
                    "system_status": "passed",
                    "all_current_domains_passed": True,
                    "minimum_authorized_replays_per_domain": 3,
                    "independent_reviewer": "AI-Agent-007",
                    "l4_registry_sha256": l4_sha,
                },
                ev,
                priv,
                "ext-key-1",
            )
            self.assertEqual(MODULE.score(ev, repo_root=repo_root, trusted_keys=trusted_keys)["score"], 90)

            ev["external_reviews"]["l4_assurance"] = _sign_review(
                "l4_assurance",
                {
                    "system_status": "passed",
                    "all_current_domains_passed": True,
                    "minimum_authorized_replays_per_domain": 3,
                    "independent_reviewer": "ext-l4-auditor-01",
                    "l4_registry_sha256": l4_sha,
                },
                ev,
                priv,
                "ext-key-1",
            )
            r100 = MODULE.score(ev, repo_root=repo_root, trusted_keys=trusted_keys)
            self.assertEqual((r100["score"], r100["grade"]), (100, "A+"))
            self.assertTrue(r100["production_ready"])

            # Tampering commit breaks signature binding.
            ev_tampered = {**ev, "audited_commit": "deadbeef"}
            self.assertEqual(MODULE.score(ev_tampered, repo_root=repo_root, trusted_keys=trusted_keys)["score"], 87)


if __name__ == "__main__":
    unittest.main(verbosity=2)
