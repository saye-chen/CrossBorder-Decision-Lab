#!/usr/bin/env python3
"""Score a generated audit evidence package using CBDS-AUDIT-2026.07-v1."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


ROOT = Path(__file__).resolve().parents[1]

WEIGHTS = {
    "A_architecture_governance": 12,
    "B_reproducibility": 12,
    "C_l1_structure": 8,
    "D_l2_contract_determinism": 12,
    "E_l3_expert_depth": 16,
    "F_cross_domain_sovereignty": 12,
    "G_scenario_resilience_capacity": 10,
    "H_security_release_supply_chain": 8,
    "I_l4_real_world_validity": 10,
}

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN_REVIEWER_TOKENS = {
    "implementer",
    "self",
    "author",
    "ai",
    "agent",
    "llm",
    "bot",
    "gpt",
    "claude",
    "gemini",
    "codex",
    "unknown",
    "tbd",
    "placeholder",
}

ATTESTATION_FILES = {
    "l3_independent_expert": "governance/domain-maturity-status.json",
    "license_privacy_owner": "governance/release-compliance-policy.json",
    "l4_assurance": "governance/l4-external-assurance-registry.json",
}


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.fullmatch(value))


def _file_sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _is_forbidden_reviewer(identity: Any) -> bool:
    raw = str(identity or "").strip().lower()
    if not raw or len(raw) < 3:
        return True
    tokens = {tok for tok in re.split(r"[^a-z0-9]+", raw) if tok}
    return bool(tokens & FORBIDDEN_REVIEWER_TOKENS)


def _decode_ed25519_public_key(key_spec: Any) -> Ed25519PublicKey | None:
    if not isinstance(key_spec, str) or not key_spec.strip():
        return None
    cleaned = key_spec.strip()
    try:
        if len(cleaned) == 64 and all(c in "0123456789abcdefABCDEF" for c in cleaned):
            return Ed25519PublicKey.from_public_bytes(bytes.fromhex(cleaned))
        raw = base64.b64decode(cleaned, validate=True)
        if len(raw) == 32:
            return Ed25519PublicKey.from_public_bytes(raw)
    except (ValueError, TypeError):
        return None
    return None


def canonical_review_payload(
    section: str,
    review: dict[str, Any],
    evidence: dict[str, Any],
) -> bytes:
    """Build deterministic canonical payload bytes signed by external Ed25519 reviewers."""
    signed_fields = {k: v for k, v in review.items() if k not in {"signature_b64", "signature_ed25519"}}
    payload = {
        "audit_standard_version": evidence.get("audit_standard_version", "CBDS-AUDIT-2026.07-v1"),
        "audited_commit": evidence.get("audited_commit"),
        "section": section,
        "review": signed_fields,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _verify_external_signature(
    section: str,
    review: dict[str, Any],
    evidence: dict[str, Any],
    trusted_keys: dict[str, str],
) -> bool:
    if not str(evidence.get("audited_commit") or "").strip():
        return False
    key_id = str(review.get("signer_key_id", "")).strip()
    sig_b64 = review.get("signature_b64") or review.get("signature_ed25519")
    if not key_id or key_id not in trusted_keys or not isinstance(sig_b64, str):
        return False
    pub_key = _decode_ed25519_public_key(trusted_keys[key_id])
    if pub_key is None:
        return False
    try:
        signature = base64.b64decode(sig_b64, validate=True)
        pub_key.verify(signature, canonical_review_payload(section, review, evidence))
        return True
    except (ValueError, InvalidSignature):
        return False


def _load_trusted_keys(repo_root: Path, override: dict[str, str] | None = None) -> dict[str, str]:
    if override is not None:
        return dict(override)
    key_file = repo_root / "governance/external-assurance-keys.json"
    data = _load_json_if_exists(key_file)
    if not data:
        return {}
    signers = data.get("trusted_signers")
    if not isinstance(signers, dict):
        return {}
    return {str(k): str(v) for k, v in signers.items() if isinstance(k, str) and isinstance(v, str)}


def _l3_expert_review_verified(
    evidence: dict[str, Any],
    repo_root: Path,
    trusted_keys: dict[str, str],
) -> bool:
    review = (evidence.get("external_reviews") or {}).get("l3_independent_expert")
    if not isinstance(review, dict):
        return False
    expected_sha = _file_sha256(repo_root / ATTESTATION_FILES["l3_independent_expert"])
    if not expected_sha or review.get("review_sha256") != expected_sha:
        return False
    return (
        review.get("status") == "verified"
        and not _is_forbidden_reviewer(review.get("reviewer_id"))
        and review.get("platform_method_evidence_verified") is True
        and _is_sha256(review.get("review_sha256"))
        and _verify_external_signature("l3_independent_expert", review, evidence, trusted_keys)
    )


def _license_privacy_owner_approved(
    evidence: dict[str, Any],
    repo_root: Path,
    trusted_keys: dict[str, str],
) -> bool:
    review = (evidence.get("external_reviews") or {}).get("license_privacy_owner")
    if not isinstance(review, dict):
        return False
    policy_path = repo_root / ATTESTATION_FILES["license_privacy_owner"]
    expected_sha = _file_sha256(policy_path)
    policy_data = _load_json_if_exists(policy_path) or {}
    repo_owner_status = policy_data.get("data_privacy", {}).get("owner_review_status")
    if not expected_sha or review.get("signoff_sha256") != expected_sha:
        return False
    if repo_owner_status != "approved":
        return False
    return (
        review.get("owner_review_status") == "approved"
        and not _is_forbidden_reviewer(review.get("owner_id"))
        and _is_sha256(review.get("signoff_sha256"))
        and _verify_external_signature("license_privacy_owner", review, evidence, trusted_keys)
    )


def _l4_external_assurance_passed(
    evidence: dict[str, Any],
    repo_root: Path,
    trusted_keys: dict[str, str],
) -> bool:
    l4 = (evidence.get("external_reviews") or {}).get("l4_assurance")
    if not isinstance(l4, dict):
        return False
    registry_path = repo_root / ATTESTATION_FILES["l4_assurance"]
    expected_sha = _file_sha256(registry_path)
    registry_data = _load_json_if_exists(registry_path) or {}
    if not expected_sha or l4.get("l4_registry_sha256") != expected_sha:
        return False
    domains = registry_data.get("domains") or []
    repo_domains_passed = bool(domains) and all(
        d.get("status") == "passed"
        and int(d.get("authorized_replays_completed", 0)) >= int(l4.get("minimum_authorized_replays_per_domain", 3))
        for d in domains
    )
    if registry_data.get("system_status") != "passed" or not repo_domains_passed:
        return False
    return (
        l4.get("system_status") == "passed"
        and l4.get("all_current_domains_passed") is True
        and int(l4.get("minimum_authorized_replays_per_domain", 0)) >= 3
        and not _is_forbidden_reviewer(l4.get("independent_reviewer"))
        and _is_sha256(l4.get("l4_registry_sha256"))
        and _verify_external_signature("l4_assurance", l4, evidence, trusted_keys)
    )


def _check_passed(checks: dict[str, bool], check_id: str, fallback: bool) -> bool:
    return checks[check_id] if check_id in checks else fallback


def score(
    evidence: dict[str, Any],
    *,
    repo_root: Path | None = None,
    trusted_keys: dict[str, str] | None = None,
) -> dict[str, Any]:
    root = repo_root or ROOT
    resolved_keys = _load_trusted_keys(root, trusted_keys)
    checks = {row["id"]: row["status"] == "PASS" for row in evidence.get("checks", [])}
    full = checks.get("full-repository-audit", False)
    compliance = checks.get("release-compliance", False)
    capacity = checks.get("erdg-capacity", False)
    security = evidence.get("security_release_scan", {}).get("status") == "PASS"
    impact = evidence.get("change_impact", {}).get("status") == "PASS"
    clean = evidence.get("workspace_clean") is True
    diff_clean = _check_passed(checks, "diff-check", True)

    # Granular per-dimension checks fall back cleanly to `full` for legacy evidence bundles.
    arch_ok = (
        _check_passed(checks, "domain-architecture", full)
        and _check_passed(checks, "system-release", full)
        and _check_passed(checks, "domain-maturity", full)
    )
    l1_ok = _check_passed(checks, "repo-structure", full)
    l2_ok = _check_passed(checks, "erdg-contracts", full) and _check_passed(checks, "report-contracts", full)
    l3_auto_ok = (
        _check_passed(checks, "release-integrity", full)
        and _check_passed(checks, "f01-release", full)
        and _check_passed(checks, "f02-release", full)
    )
    sovereignty_ok = (
        _check_passed(checks, "cross-skill-integration", full)
        and _check_passed(checks, "joint-cross-domain", full)
    )
    resilience_ok = _check_passed(checks, "professional-depth", full)

    l3_external_ok = _l3_expert_review_verified(evidence, root, resolved_keys)
    owner_compliance_ok = _license_privacy_owner_approved(evidence, root, resolved_keys)
    l4_ok = _l4_external_assurance_passed(evidence, root, resolved_keys)

    a_score = 12 if arch_ok else (6 if full else 0)
    b_score = 12 if (clean and diff_clean and (full or arch_ok)) else (9 if (diff_clean and (full or arch_ok)) else 0)
    c_score = 8 if l1_ok else 0
    d_score = 12 if l2_ok else 0
    e_base = 14 if l3_auto_ok else (10 if full else 0)
    e_score = e_base + (2 if (l3_auto_ok and l3_external_ok) else 0)
    f_score = 12 if sovereignty_ok else 0
    g_score = (8 if resilience_ok else 0) + (2 if capacity else 0)
    h_base = 7 if (security and compliance and impact) else (4 if security else 0)
    h_score = h_base + (1 if (h_base == 7 and owner_compliance_ok) else 0)
    i_score = 10 if (l4_ok and clean and l3_auto_ok and sovereignty_ok) else 0

    dimensions = {
        "A_architecture_governance": a_score,
        "B_reproducibility": b_score,
        "C_l1_structure": c_score,
        "D_l2_contract_determinism": d_score,
        "E_l3_expert_depth": e_score,
        "F_cross_domain_sovereignty": f_score,
        "G_scenario_resilience_capacity": g_score,
        "H_security_release_supply_chain": h_score,
        "I_l4_real_world_validity": i_score,
    }
    hard_gates = {
        "G0_fixed_audit_object": "PASS" if (clean and diff_clean) else "PARTIAL_DIRTY_WORKTREE",
        "G1_redline_security": "PASS" if (security and compliance) else "FAIL",
        "G2_l1_l2_baseline": "PASS" if (l1_ok and l2_ok) else "FAIL",
        "G3_sovereignty_lineage": "PASS" if sovereignty_ok else "FAIL",
        "G4_change_impact_closure": "PASS" if impact else "FAIL",
        "G5_l4_real_replay": "PASS" if i_score == 10 else "CONTROLLED_EXTERNAL_GATE",
    }
    total = sum(dimensions.values())
    all_gates_pass = all(status == "PASS" for status in hard_gates.values())
    production_ready = bool(i_score == 10 and all_gates_pass)
    grade = (
        "A+" if total >= 95
        else "A" if total >= 90
        else "B" if total >= 80
        else "C" if total >= 70
        else "D" if total >= 60
        else "F"
    )
    limitations: list[str] = []
    if not clean:
        limitations.append("B retains three points until changes are committed to a clean repository snapshot.")
    if e_score < WEIGHTS["E_l3_expert_depth"]:
        limitations.append("L3 retains two points for independent expert review and broader platform-method evidence.")
    if h_score < WEIGHTS["H_security_release_supply_chain"]:
        limitations.append("H retains one point for accountable owner license/privacy review.")
    if i_score < WEIGHTS["I_l4_real_world_validity"]:
        limitations.append("I remains zero until authorized real replay and independent outcome review close L4.")

    return {
        "audit_standard_version": "CBDS-AUDIT-2026.07-v1",
        "score": total,
        "maximum": 100,
        "grade": grade,
        "maturity": "production ready" if production_ready else "controlled pilot",
        "dimensions": {
            key: {"score": dimensions[key], "maximum": WEIGHTS[key]} for key in WEIGHTS
        },
        "hard_gates": hard_gates,
        "production_ready": production_ready,
        "limitations": limitations,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--trusted-keys", type=Path)
    args = parser.parse_args()
    keys_override = None
    if args.trusted_keys is not None:
        raw_keys = json.loads(args.trusted_keys.read_text(encoding="utf-8"))
        signers = raw_keys.get("trusted_signers", raw_keys)
        keys_override = {str(k): str(v) for k, v in signers.items()}
    result = score(
        json.loads(args.evidence.read_text(encoding="utf-8")),
        repo_root=args.repo_root,
        trusted_keys=keys_override,
    )
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        if args.output.exists():
            raise SystemExit(f"Refusing to overwrite: {args.output}")
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
