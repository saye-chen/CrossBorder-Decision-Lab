"""Recompute evidence from a Codex panel directory without running trace commands."""

import json, sys
from pathlib import Path
from audit_codex_panel import trace, require, panel, ENV
from professional_review import coverage
from run_starter import digest
from execution_benchmark import build

WEIGHTS = {
    "intent": 10,
    "method": 15,
    "data": 15,
    "calculation": 20,
    "coordination": 15,
    "risk": 10,
    "action": 10,
    "evidence": 5,
}


def grade(scores, applicable, critical):
    require(
        type(critical) is int
        and critical >= 0
        and set(scores) == set(applicable)
        and 0 < len(scores) <= len(WEIGHTS),
        "coverage",
    )
    require(
        all(
            k in WEIGHTS and type(v) is int and 0 <= v <= WEIGHTS[k]
            for k, v in scores.items()
        ),
        "points",
    )
    return dict(
        score=100 * sum(scores.values()) / sum(WEIGHTS[k] for k in scores),
        veto=critical > 0,
    )


def audit(root):
    p = json.loads((root / "plan.json").read_text())
    require(
        digest({k: p[k] for k in ("base", "cases", "profiles")}) == p["benchmark_hash"],
        "plan",
    )
    if "Q01" in p["cases"]:
        require(p["cases"] == build(), "business cases changed")
    rows = []
    for f in sorted(root.glob("runs/*/stats.json")):
        a, c = f.parent.name.split("-")
        spec = p["cases"][c]
        case = spec.get("case")
        row = trace(f.parent, p, a, c)
        ev = list(map(json.loads, (f.parent / "events.jsonl").read_text().splitlines()))
        owners = spec["owners"]
        if owners and a != "none":
            row["evidence"] = coverage(ev, owners, case)
        if case:
            cmds = [
                e["item"]
                for e in ev
                if e["type"] == "item.completed"
                and e["item"].get("type") == "command_execution"
            ]
            row["attempt"] = [
                i["id"] for i in cmds if "execute_case.py" in i["command"]
            ]
            row["blocked"] = [
                i["id"]
                for i in cmds
                if i["id"] in row["attempt"]
                and i["exit_code"] == 2
                and '"status": "blocked"' in i["aggregated_output"]
            ]
            row["required_calculation"] = spec["anchor"] is not None
        rows.append(row)
    require(len({x["trace_ref"] for x in rows}) == len(rows), "thread reuse")
    return rows


def complete(root):
    """Require all declared cells, disjoint sessions, fixed plan and environment per cohort."""
    panel(root)
    main = audit(root)
    business = audit(root / "business")

    def cells(rows):
        return {(x["arm"], x["case"]) for x in rows}

    require(
        cells(business)
        == {(arm, c) for arm in ("none", "base", "candidate") for c in build()}
        and len(business) == 60,
        "business incomplete",
    )
    results = {"routing": main, "business": business}
    for suffix, base, expected in (
        ("A", main, {"R17", "R18", "R19"}),
        ("B", business, {"Q02", "Q08", "J01"}),
    ):
        env = {tuple(r[k] for k in ENV) for r in base}
        require(
            len(env) == 1
            and all(isinstance(s, str) and s.strip() for s in next(iter(env))),
            "environment drift",
        )
        for i in (1, 2):
            name = f"stability{i}{suffix}"
            rows = audit(root / name)
            require(
                len(rows) == 3 and cells(rows) == {("candidate", c) for c in expected},
                "repeat cells",
            )
            require(
                all(
                    x["benchmark_hash"] == base[0]["benchmark_hash"]
                    and tuple(x[k] for k in ENV) in env
                    for x in rows
                ),
                "repeat drift",
            )
            results[name] = rows
    require(
        len({r["trace_ref"] for rows in results.values() for r in rows}) == 138,
        "duplicate session",
    )
    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--complete", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            (complete if args.complete else audit)(args.root),
            ensure_ascii=False,
            indent=2,
        )
    )
