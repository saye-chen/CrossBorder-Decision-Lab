#!/usr/bin/env python3
"""Deterministic D05 coverage and escalation models; never issues professional opinions."""
from __future__ import annotations

from collections.abc import Iterable
import datetime as dt
import json
from pathlib import Path

RESERVED_PROFESSIONAL_TYPES = {"customs_hs", "ip_screening", "tax_customs"}
HIGH_RISK_CLAIM_TAGS = {"medical", "health", "safety", "environmental", "comparative", "absolute", "children"}
DEFAULT_MATRIX_PATH = Path(__file__).resolve().parents[1] / "references/market-access-baseline-matrix.json"


def evaluate_coverage(required: Iterable[str], matched: Iterable[str], mismatched: Iterable[str], unknown: Iterable[str]) -> str:
    required_set = set(required)
    matched_set = set(matched)
    mismatch_set = set(mismatched)
    unknown_set = set(unknown)
    if not required_set:
        return "inconclusive"
    if (matched_set | mismatch_set | unknown_set) - required_set:
        return "inconclusive"
    if mismatch_set:
        return "not_covered"
    if unknown_set or matched_set != required_set:
        return "partially_covered"
    return "covered"


def assess_claim(*, direct_evidence: bool, object_match: bool, scope_match: bool, current: bool, risk_tags: Iterable[str], professional_opinion: bool) -> dict:
    tags = set(risk_tags)
    high_risk = bool(tags & HIGH_RISK_CLAIM_TAGS)
    gaps = []
    if not direct_evidence: gaps.append("direct_evidence")
    if not object_match: gaps.append("object_match")
    if not scope_match: gaps.append("scope_match")
    if not current: gaps.append("current_evidence")
    if high_risk and not professional_opinion: gaps.append("qualified_professional_review")
    return {
        "result": "covered" if not gaps else "review_required" if gaps == ["qualified_professional_review"] else "not_covered",
        "gaps": gaps,
        "professional_review_required": high_risk,
        "claim_upgrade_allowed": False,
    }


def route_assessment(assessment_type: str, *, active_hit: bool = False, unresolved: bool = False, unavailable_source: bool = False) -> dict:
    review = assessment_type in RESERVED_PROFESSIONAL_TYPES or active_hit or unresolved or unavailable_source
    if unavailable_source or unresolved:
        result = "inconclusive"
    elif active_hit:
        result = "review_required"
    elif assessment_type in RESERVED_PROFESSIONAL_TYPES:
        result = "review_required"
    else:
        result = "screening_only"
    return {"result": result, "professional_review_required": review, "confirmed_professional_conclusion": False}


def certificate_coverage(required: dict, certificate: dict) -> dict:
    dimensions = ["issuer", "holder", "standard", "standard_version", "model", "bom_version", "factory", "sample_batch", "jurisdiction", "use", "validity"]
    matched, mismatched, unknown = [], [], []
    for key in dimensions:
        wanted, actual = required.get(key), certificate.get(key)
        if wanted in (None, "") or actual in (None, ""):
            unknown.append(key)
        elif wanted == actual:
            matched.append(key)
        else:
            mismatched.append(key)
    return {"result": evaluate_coverage(dimensions, matched, mismatched, unknown), "matched": matched, "mismatched": mismatched, "unknown": unknown}

def assess_transaction_chain(d: dict) -> dict:
    required=("seller","buyer","importer","ship_from","ship_to","goods_flow","funds_flow","incoterm","valuation_basis","origin","hs_candidate","business_time")
    missing=[x for x in required if not d.get(x)]; conflicts=[]
    if d.get("importer") and d.get("declared_importer") and d["importer"]!=d["declared_importer"]: conflicts.append("importer_identity")
    if d.get("origin") and d.get("certificate_origin") and d["origin"]!=d["certificate_origin"]: conflicts.append("origin")
    return {"result":"review_required" if not missing and not conflicts else "inconclusive","missing":missing,"conflicts":conflicts,"tax_or_customs_conclusion_issued":False}

def assess_claim_context(d: dict) -> dict:
    required=("claim_id","text","language","medium","audience","object_version","country","platform","evidence_ids","valid_until")
    missing=[x for x in required if not d.get(x)]; mismatch=[]
    if d.get("evidence_object_version")!=d.get("object_version"):mismatch.append("object_version")
    if d.get("evidence_mediums") and d.get("medium") not in d["evidence_mediums"]:mismatch.append("medium")
    return {"result":"covered" if not missing and not mismatch else "not_covered","missing":missing,"mismatched":mismatch,"copy_rewrite_cannot_inherit_evidence":bool(mismatch)}


def screen_compliance_matrix(d: dict, matrix_path: Path = DEFAULT_MATRIX_PATH) -> dict:
    """Offline batch screening against the versioned LTMA market-access baseline matrix."""
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    as_of_raw = d.get("as_of_date") or dt.date.today().isoformat()
    as_of = dt.date.fromisoformat(as_of_raw)
    expires = dt.date.fromisoformat(matrix["expires_at"])
    if as_of > expires:
        return {
            "status": "inconclusive_expired_matrix",
            "matrix_id": matrix["matrix_id"],
            "expires_at": matrix["expires_at"],
            "confirmed_professional_conclusion": False,
            "action_ceiling": "refresh_matrix_and_collect_evidence",
        }

    jurisdiction = str(d.get("jurisdiction", "")).upper().strip()
    if not jurisdiction:
        return {
            "status": "inconclusive_missing_jurisdiction",
            "matrix_id": matrix["matrix_id"],
            "confirmed_professional_conclusion": False,
            "action_ceiling": "collect_evidence",
        }

    attributes = set(d.get("product_attributes", [])) | {"general_consumer_goods"}
    held_certs = set(d.get("held_certifications", []))
    claim_text = str(d.get("marketing_copy", "")).lower()

    required_certs: set[str] = set()
    triggered_rules: list[str] = []
    review_triggers: list[str] = []
    hazmat_flag = False
    for rule in matrix.get("attribute_rules", []):
        if rule["attribute"] in attributes and jurisdiction in rule["jurisdictions"]:
            triggered_rules.append(rule["rule_id"])
            required_certs.update(rule["required_certifications"])
            review_triggers.append(rule["review_trigger"])
            hazmat_flag = hazmat_flag or bool(rule.get("hazmat_flag"))

    missing_certs = sorted(required_certs - held_certs)
    claim_hits = []
    redline_hit = False
    for entry in matrix.get("prohibited_claim_keywords", []):
        if entry["keyword"].lower() in claim_text:
            claim_hits.append(entry)
            if entry["severity"] == "redline":
                redline_hit = True

    if redline_hit or missing_certs:
        status = "blocked_screening_gap"
        ceiling = "collect_evidence_or_strip_claims"
    elif claim_hits or review_triggers:
        status = "review_required"
        ceiling = "reversible_preparation"
    else:
        status = "screening_only_clear"
        ceiling = "screening_only"

    return {
        "status": status,
        "matrix_id": matrix["matrix_id"],
        "jurisdiction": jurisdiction,
        "triggered_rules": sorted(set(triggered_rules)),
        "required_certifications": sorted(required_certs),
        "missing_certifications": missing_certs,
        "hazmat_flag": hazmat_flag,
        "claim_hits": claim_hits,
        "review_triggers": sorted(set(review_triggers)),
        "action_ceiling": ceiling,
        "confirmed_professional_conclusion": False,
    }
