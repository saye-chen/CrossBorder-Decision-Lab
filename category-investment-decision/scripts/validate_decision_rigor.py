#!/usr/bin/env python3
"""CIDM 严苛门禁（在 ERDG 契约之上只加严、不放宽）。

先执行共享的 `validate_decision_contract.py`（ERDG-CONTRACT-2026.07），再追加
CIDM 专属规则。任何一条不通过都输出 `BLOCKED: ...` 并以非零码退出。

追加规则（与 references/scoring-model.md「对称下调锚点与修正上限」和
references/kernel/decision-kernel.md 的最小输出契约一致）：

1. 五道门槛台账 `gate_verdicts` 必填（投资类决策）：五道门槛各一条，
   verdict ∈ {pass, fail, inconclusive}；判 pass 必须有 `numeric_basis` 与可回指
   的 `evidence_ids`。`inconclusive` 必须有 `missing_data`。
2. claim 状态为 `validated` 时必须至少引用一条证据，禁止“无证据已验证”。
3. 评分修正（adjustments 同时给出 original_score / proposed_score）：
   - 单维净修正 |Δ| ≤ 1 分，全部修正合计 |Δ| ≤ 2 分；
   - 任何 |Δ| > 0 的修正必须写明 `trigger_anchor`（触发的增强锚点）；
   - 下调（Δ < 0）必须给出 `counterexample_evidence_ids`，且引用真实存在的证据；
   - `accepted_by` 必须是决策 owner（与 ERDG 一致，这里复核）。
4. 修正不得声明生效（effective_now）但缺少 owner 重算标记——ERDG 已查，
   这里同样复核，防止绕过。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
_CONTRACT_ENTRY = _HERE.with_name("validate_decision_contract.py")
_spec = importlib.util.spec_from_file_location("cidm_decision_contract", _CONTRACT_ENTRY)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"cannot load decision contract validator: {_CONTRACT_ENTRY}")
_contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_contract)

OWNER = "category-investment-decision"
INVESTMENT_DECISIONS = {"investment", "capital_portfolio", "lifecycle_capital"}
MAX_DIMENSION_DELTA = 1.0
MAX_TOTAL_DELTA = 2.0

GATE_ALIASES = {
    "market_size": "market_size",
    "市场够大吗": "market_size",
    "entry_feasibility": "entry_feasibility",
    "进得去吗": "entry_feasibility",
    "profitability": "profitability",
    "能赚钱吗": "profitability",
    "compliance_ip": "compliance_ip",
    "能卖吗": "compliance_ip",
    "wedge": "wedge",
    "凭什么是你": "wedge",
}
REQUIRED_GATES = ("market_size", "entry_feasibility", "profitability", "compliance_ip", "wedge")
VERDICTS = {"pass", "fail", "inconclusive"}


def nonempty(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict)):
        return bool(value)
    return value is not None


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _evidence_index(payload: dict[str, Any]) -> dict[str, dict]:
    evidence = payload.get("evidence")
    if not isinstance(evidence, list):
        return {}
    return {
        item["id"]: item
        for item in evidence
        if isinstance(item, dict) and nonempty(item.get("id"))
    }


def _gate_errors(payload: dict[str, Any], evidence_ids: set[str]) -> list[str]:
    errors: list[str] = []
    gates = payload.get("gate_verdicts")
    if not isinstance(gates, list) or not gates:
        return ["CIDM rigor: gate_verdicts 必填，五道门槛必须逐项判定"]
    seen: dict[str, dict] = {}
    for index, gate in enumerate(gates):
        if not isinstance(gate, dict):
            errors.append(f"gate_verdicts[{index}] 必须是对象")
            continue
        raw_name = gate.get("gate")
        canonical = GATE_ALIASES.get(raw_name) if isinstance(raw_name, str) else None
        if canonical is None:
            # Accept a gate item that uses `id` instead of `gate`.
            canonical = GATE_ALIASES.get(gate.get("id")) if isinstance(gate.get("id"), str) else None
        if canonical is None:
            errors.append(f"gate_verdicts[{index}] 未知门槛: {raw_name!r}")
            continue
        if canonical in seen:
            errors.append(f"gate_verdicts 重复门槛: {canonical}")
        seen[canonical] = gate
        verdict = gate.get("verdict")
        if verdict not in VERDICTS:
            errors.append(f"门槛 {canonical} verdict 必须是 pass/fail/inconclusive")
            continue
        refs = gate.get("evidence_ids")
        if not isinstance(refs, list) or not refs:
            errors.append(f"门槛 {canonical} 缺少 evidence_ids")
            refs = []
        unknown = [ref for ref in refs if ref not in evidence_ids]
        if unknown:
            errors.append(f"门槛 {canonical} 引用未知证据: {unknown}")
        if verdict == "pass":
            basis = gate.get("numeric_basis")
            if not nonempty(basis):
                errors.append(f"门槛 {canonical} 判 pass 必须有 numeric_basis（数值或证据口径），不接受空泛通过")
            if not refs:
                errors.append(f"门槛 {canonical} 判 pass 必须引用证据")
        if verdict == "inconclusive" and not nonempty(gate.get("missing_data")):
            errors.append(f"门槛 {canonical} 判 inconclusive 必须写 missing_data")
    missing = [gate for gate in REQUIRED_GATES if gate not in seen]
    if missing:
        errors.append(f"gate_verdicts 缺少门槛: {missing}")
    return errors


def _claim_errors(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    claims = payload.get("claims")
    if not isinstance(claims, list):
        return errors
    for claim in claims:
        if not isinstance(claim, dict):
            continue
        claim_id = claim.get("id")
        refs = claim.get("evidence_ids")
        if claim.get("state") == "validated" and (not isinstance(refs, list) or not refs):
            errors.append(f"claim {claim_id} 状态为 validated 但未引用任何证据")
    return errors


def _adjustment_errors(payload: dict[str, Any], evidence_ids: set[str]) -> list[str]:
    errors: list[str] = []
    adjustments = payload.get("adjustments")
    if not isinstance(adjustments, list):
        return errors
    total_delta = 0.0
    for index, adjustment in enumerate(adjustments):
        if not isinstance(adjustment, dict):
            continue
        adjustment_id = adjustment.get("id", f"index-{index}")
        original = adjustment.get("original_score")
        proposed = adjustment.get("proposed_score")
        if not (_is_number(original) and _is_number(proposed)):
            continue
        delta = proposed - original
        if abs(delta) <= 0:
            continue
        if abs(delta) > MAX_DIMENSION_DELTA + 1e-9:
            errors.append(
                f"adjustment {adjustment_id} 单维净修正 {delta:+g} 超过 ±{MAX_DIMENSION_DELTA:g}"
            )
        total_delta += abs(delta)
        if not nonempty(adjustment.get("trigger_anchor")):
            errors.append(f"adjustment {adjustment_id} 有分数修正但未写明 trigger_anchor")
        if delta < 0:
            counterexamples = adjustment.get("counterexample_evidence_ids")
            if not isinstance(counterexamples, list) or not counterexamples:
                errors.append(f"adjustment {adjustment_id} 下调分数必须给出 counterexample_evidence_ids")
            else:
                unknown = [ref for ref in counterexamples if ref not in evidence_ids]
                if unknown:
                    errors.append(f"adjustment {adjustment_id} 引用未知反例证据: {unknown}")
        if adjustment.get("effective_now"):
            if adjustment.get("accepted_by") != OWNER or adjustment.get("recomputed_by") != OWNER:
                errors.append(f"adjustment {adjustment_id} 生效修正必须由 {OWNER} 接受并重算")
    if total_delta > MAX_TOTAL_DELTA + 1e-9:
        errors.append(
            f"adjustments 全部修正合计 {total_delta:g} 超过 ±{MAX_TOTAL_DELTA:g}"
        )
    return errors


def validate(payload: dict[str, Any]) -> list[str]:
    errors = list(_contract.validate(payload))
    if not isinstance(payload, dict):
        return errors
    if payload.get("decision_owner") != OWNER:
        return errors
    evidence_ids = set(_evidence_index(payload))
    errors.extend(_claim_errors(payload))
    if payload.get("decision_type") in INVESTMENT_DECISIONS:
        errors.extend(_gate_errors(payload, evidence_ids))
    errors.extend(_adjustment_errors(payload, evidence_ids))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path, help="JSON decision contract")
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    if not isinstance(payload, dict):
        print("INVALID: root must be an object", file=sys.stderr)
        return 2
    errors = validate(payload)
    if errors:
        for error in errors:
            print(f"BLOCKED: {error}", file=sys.stderr)
        return 1
    print("PASS: CIDM rigor gate passed (ERDG contract + symmetric adjustment cap + five gates + claim evidence)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())