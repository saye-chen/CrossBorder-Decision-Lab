#!/usr/bin/env python3
"""Gate B：CIDM 内容可信度盲评（非实现者复核）。

Gate A（结构/血缘/门槛/修正）由 validate_decision_contract.py 与
validate_decision_rigor.py 机器执行；Gate B 回答“论证是否站得住”：让人在看不到
结论与分数的情况下读证据和推理，复述判断、指出最弱假设与一条未被证据支撑的主张。

两个子命令：

  prepare  从正式报告生成遮蔽结论/评分的盲评包 + 答卷模板 + 元数据
  evaluate 读取答卷与元数据，做确定性比对并输出 PASS/BLOCKED

只做核对，不修改报告，不联网。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

TIERS = ("不建议进入", "仅观察或内容测款", "谨慎进入", "建议进入")

MASK_PATTERNS = [
    re.compile(r"总分"),
    re.compile(r"加权总分"),
    re.compile(r"建议进入|谨慎进入|仅观察|内容测款|不建议进入"),
    re.compile(r"结论\s*[:：]"),
    re.compile(r"决策\s*[:：]"),
    re.compile(r"整体置信度"),
    re.compile(r"决策档位"),
    re.compile(r"投资姿态"),
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def mask_report(text: str) -> tuple[str, int]:
    out_lines: list[str] = []
    masked = 0
    for line in text.splitlines():
        if any(pattern.search(line) for pattern in MASK_PATTERNS):
            out_lines.append("> [已遮蔽：结论/评分]")
            masked += 1
        else:
            out_lines.append(line)
    return "\n".join(out_lines) + "\n", masked


def _tier_in(text: str) -> str | None:
    for tier in TIERS:
        if tier in text:
            return tier
    return None


def extract_declared_conclusion(report: str) -> str | None:
    # Prefer an explicit "决策：X" / "结论：X" line, else the first tier token.
    for line in report.splitlines():
        if re.search(r"(决策|结论)\s*[:：]", line):
            tier = _tier_in(line)
            if tier:
                return tier
    return _tier_in(report)


def extract_declared_weakest_assumption(report: str) -> str | None:
    for line in report.splitlines():
        if "最弱假设" in line:
            cleaned = re.sub(r"^[>\-*\s#]+", "", line)
            cleaned = re.split(r"最弱假设\s*[:：]?", cleaned, maxsplit=1)[-1].strip(" ：:*")
            if cleaned:
                return cleaned
    return None


def bigrams(text: str) -> set[str]:
    normalized = re.sub(r"\s+", "", text)
    return {normalized[i : i + 2] for i in range(len(normalized) - 1)} or {normalized}


def overlap_ratio(a: str, b: str) -> float:
    left, right = bigrams(a), bigrams(b)
    if not left or not right:
        return 0.0
    return len(left & right) / min(len(left), len(right))


def prepare(report_path: Path, out_dir: Path, author_id: str) -> dict:
    report = report_path.read_text(encoding="utf-8")
    blind_text, masked = mask_report(report)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "blind_review.md").write_text(blind_text, encoding="utf-8")
    template = {
        "reviewer_id": "",
        "reviewed_at": "",
        "restated_conclusion": "从以下四档中选一个：建议进入 / 谨慎进入 / 仅观察或内容测款 / 不建议进入",
        "weakest_assumption": "",
        "unsupported_claim": "",
    }
    (out_dir / "reviewer_answers.json").write_text(
        json.dumps(template, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    meta = {
        "gate": "B",
        "report_path": str(report_path),
        "report_sha256": sha256_text(report),
        "author_id": author_id,
        "masked_lines": masked,
        "blind_packet": "blind_review.md",
        "answers_template": "reviewer_answers.json",
    }
    (out_dir / "blind_review_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return meta


def evaluate(meta_path: Path, answers_path: Path) -> dict:
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    answers = json.loads(answers_path.read_text(encoding="utf-8"))
    report_path = Path(meta["report_path"])
    errors: list[str] = []
    checks: dict[str, bool] = {}

    if not report_path.is_file():
        errors.append(f"report missing: {report_path}")
        return {"gate": "B", "status": "BLOCKED", "checks": {}, "errors": errors}
    report = report_path.read_text(encoding="utf-8")
    checks["blind_packet_still_matches_report"] = sha256_text(report) == meta.get("report_sha256")
    if not checks["blind_packet_still_matches_report"]:
        errors.append("报告在盲评后被改动：sha256 不一致，需重新 prepare")

    reviewer = str(answers.get("reviewer_id", "")).strip()
    checks["reviewer_is_not_author"] = bool(reviewer) and reviewer != str(meta.get("author_id", "")).strip()
    if not checks["reviewer_is_not_author"]:
        errors.append("reviewer_id 缺失或与 author_id 相同（非实现者复核）")

    checks["reviewed_at_recorded"] = bool(str(answers.get("reviewed_at", "")).strip())
    if not checks["reviewed_at_recorded"]:
        errors.append("reviewed_at 缺失")

    restated = str(answers.get("restated_conclusion", "")).strip()
    declared = extract_declared_conclusion(report)
    reviewer_tier = _tier_in(restated)
    checks["conclusion_restated"] = reviewer_tier is not None and declared is not None and reviewer_tier == declared
    if not checks["conclusion_restated"]:
        errors.append(f"复述结论与报告声明不一致（报告={declared!r}，复核者={reviewer_tier!r}）")

    weakest_answer = str(answers.get("weakest_assumption", "")).strip()
    declared_weakest = extract_declared_weakest_assumption(report)
    ratio = overlap_ratio(weakest_answer, declared_weakest) if weakest_answer and declared_weakest else 0.0
    checks["weakest_assumption_identified"] = bool(weakest_answer) and ratio >= 0.5
    if not checks["weakest_assumption_identified"]:
        errors.append(f"最弱假设未识别（重合度 {ratio:.2f} < 0.50）")

    unsupported = str(answers.get("unsupported_claim", "")).strip()
    checks["unsupported_claim_flagged"] = len(unsupported) >= 8
    if not checks["unsupported_claim_flagged"]:
        errors.append("未指出至少一条未被证据支撑的主张（unsupported_claim 为空或过短）")

    status = "PASS" if all(checks.values()) and not errors else "BLOCKED"
    return {
        "gate": "B",
        "status": status,
        "report_sha256": meta.get("report_sha256"),
        "reviewer_id": reviewer,
        "checks": checks,
        "weakest_assumption_overlap": round(ratio, 3),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_prepare = sub.add_parser("prepare")
    p_prepare.add_argument("--report", type=Path, required=True)
    p_prepare.add_argument("--out-dir", type=Path, required=True)
    p_prepare.add_argument("--author-id", default="cidm-author")

    p_eval = sub.add_parser("evaluate")
    p_eval.add_argument("--meta", type=Path, required=True)
    p_eval.add_argument("--answers", type=Path, required=True)
    p_eval.add_argument("--out", type=Path)

    args = parser.parse_args(argv)
    if args.command == "prepare":
        meta = prepare(args.report, args.out_dir, args.author_id)
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return 0
    result = evaluate(args.meta, args.answers)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())