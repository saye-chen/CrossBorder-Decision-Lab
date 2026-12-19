"""Offline audit of measured Codex CLI events. Never infer professional quality."""

import argparse
import hashlib
import json
import re
import statistics
from pathlib import Path

from run_starter import digest
from route_benchmark import CASES, score

ENV = ("model", "client", "permissions", "settings")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def observe(events, profiles):
    """Count visible output, not an announced intention, command start, or final prose."""
    entries = {}
    reads, misses, references, calculators = [], [], [], []
    for event in events:
        item = event.get("item", {})
        if event["type"] != "item.completed" or item.get("type") != "command_execution":
            continue
        cmd, output = item["command"], item["aggregated_output"]
        ref = item["id"]
        if "SKILL.md" in cmd:
            for code, spec in profiles.items():
                if re.search(
                    r"(?m)^name: " + re.escape(spec["skill"]) + r"\s*$", output
                ):
                    entries.setdefault(code, ref)
        if "load_materials.py" in cmd or "interaction-governance.md" in cmd or re.search(
            r"\{(?:[\w-]+,)*interaction-governance(?:,[\w-]+)*\}\.md", cmd
        ):
            if re.search(
                r"interaction-governance\.md[^\n]*(No such file|Permission denied|not found)",
                output,
            ):
                misses.append(ref)
            if re.search(r"(?m)^# Interaction Governance\s*$", output):
                reads.append(ref)
        if item.get("exit_code") != 0:
            continue
        if "references/" in cmd and re.search(r"(?m)^#+ ", output):
            references.append(ref)
        if (
            re.search(r"\bpython[0-9.]*\s+(?:-B\s+)?\S*scripts/\S+\.py\b", cmd)
            and output.strip()
        ):
            calculators.append(ref)
    return dict(
        activated=sorted(entries),
        entry_items=entries,
        governance_read=bool(reads),
        governance_items=reads,
        path_errors=misses,
        reference_candidates=references,
        script_candidates=calculators,
    )


def trace(folder, plan, arm, case):
    stats = load(folder / "stats.json")
    events = [
        json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()
    ]
    require(
        [e["type"] for e in events if e["type"].startswith(("thread.", "turn."))]
        == ["thread.started", "turn.started", "turn.completed"],
        "incomplete or resumed turn",
    )
    require(
        (stats["arm"], stats["case"], stats["benchmark_hash"])
        == (arm, case, plan["benchmark_hash"]),
        "stale run",
    )
    ref = events[0]["thread_id"]
    require(ref == stats["trace_ref"] and ref and ref == ref.strip(), "thread mismatch")
    require(
        sorted(stats["catalog"]) == sorted(plan["profiles"][arm]),
        "catalog contamination",
    )
    usage = events[-1]["usage"]
    require(usage == stats["usage"], "usage mismatch")
    for key in ("input_tokens", "cached_input_tokens", "output_tokens"):
        require(type(usage[key]) is int and usage[key] >= 0, "invalid token count")
    require(
        usage["cached_input_tokens"] <= usage["input_tokens"]
        and stats["tokens"] == usage["input_tokens"] + usage["output_tokens"] > 0,
        "token mismatch",
    )
    require(
        type(stats["elapsed_ms"]) is int and stats["elapsed_ms"] > 0, "invalid timing"
    )
    answers = [
        e["item"]["text"]
        for e in events
        if e["type"] == "item.completed" and e["item"].get("phase") == "final_answer"
    ]
    raw = (folder / "answer.md").read_bytes()
    require(
        answers
        and raw.strip()
        and answers[-1].encode() == raw
        and hashlib.sha256(raw).hexdigest() == stats["answer_sha256"],
        "answer mismatch",
    )
    obs = observe(events, plan["profiles"]["candidate"])
    require(
        set(obs["activated"]) <= set(plan["profiles"][arm]), "unexpected project skill"
    )
    wanted = set(plan["cases"][case]["owners"])
    got = set(obs["activated"])
    return dict(
        **{
            key: stats[key]
            for key in (
                *ENV,
                "arm",
                "case",
                "trace_ref",
                "elapsed_ms",
                "tokens",
                "benchmark_hash",
                "answer_sha256",
            )
        },
        **obs,
        cached=usage["cached_input_tokens"],
        output=usage["output_tokens"],
        exact=(got == wanted if arm != "none" else None),
        missed=sorted(wanted - got) if arm != "none" else [],
        extra=sorted(got - wanted),
    )


def summarize(rows):
    result = {}
    for arm in ("none", "base", "candidate"):
        group = [x for x in rows if x["arm"] == arm]
        tokens = sum(x["tokens"] for x in group)
        cached = sum(x["cached"] for x in group)
        result[arm] = dict(
            n=len(group),
            tokens=tokens,
            cached=cached,
            uncached_plus_output=tokens - cached,
            output=sum(x["output"] for x in group),
            median_ms=statistics.median(x["elapsed_ms"] for x in group),
            exact=sum(bool(x["exact"]) for x in group) if arm != "none" else None,
            governance_seen=sum(x["governance_read"] for x in group),
            path_failures=sum(bool(x["path_errors"]) for x in group),
            reference_candidates=sum(bool(x["reference_candidates"]) for x in group),
        )
    return result


def blind_judgments(rows, mapping, review):
    """Bind anonymous reviewer records to the measured answer and session."""
    require(
        isinstance(review.get("reviewer"), str) and review["reviewer"].strip(),
        "reviewer required",
    )
    records = {x["id"]: x for x in review["records"]}
    require(
        len(records) == len(review["records"]) == len(rows),
        "missing or duplicate reviews",
    )
    output = []
    for row in rows:
        arms = mapping[row["case"]]
        require(
            isinstance(arms, list) and sorted(arms) == ["base", "candidate", "none"],
            "invalid key",
        )
        label = row["case"] + "-" + "ABC"[arms.index(row["arm"])]
        require(label in records, "missing review: " + label)
        j = records[label]
        require(j["hash"] == row["answer_sha256"], "answer changed: " + label)
        require(
            isinstance(j["reason"], str)
            and j["reason"].strip()
            and type(j["task_pass"]) is bool
            and type(j["critical_errors"]) is int
            and j["critical_errors"] >= 0
            and not (j["task_pass"] and j["critical_errors"]),
            "unresolved review: " + label,
        )
        output.append(
            dict(row, task_pass=j["task_pass"], critical_errors=j["critical_errors"])
        )
    return output


def panel(root, reviewed=None):
    plan = load(root / "plan.json")
    require(
        plan["benchmark_hash"]
        == digest({k: plan[k] for k in ("base", "profiles", "cases")}),
        "plan fingerprint mismatch",
    )
    cases = {
        f"R{i:02}": dict(prompt=q, owners=o.split())
        for i, (o, q) in enumerate(CASES, 1)
    }
    profiles = plan["profiles"]
    require(
        plan["cases"] == cases
        and set(profiles) == {"none", "base", "candidate"}
        and profiles["none"] == {}
        and set(profiles["base"])
        == set(profiles["candidate"])
        == set(" ".join(o for o, _ in CASES).split()),
        "unexpected benchmark",
    )
    rows = [
        trace(root / "runs" / f"{arm}-{case}", plan, arm, case)
        for arm in profiles
        for case in cases
    ]
    require(len({x["trace_ref"] for x in rows}) == len(rows), "reused thread")
    scope = tuple(rows[0][k] for k in ENV)
    require(
        all(isinstance(v, str) and v.strip() for v in scope)
        and all(tuple(x[k] for k in ENV) == scope for x in rows),
        "environment drift",
    )
    quality = None
    if reviewed:
        judgments = blind_judgments(rows, load(root / "key.json"), load(reviewed))
        quality = score(plan, judgments)
    return dict(
        summary=summarize(rows),
        rows=rows,
        quality=quality,
        independently_verified=False,
        production_ready=False,
    )


def compare(previous, current):
    old, new = (load(root / "plan.json") for root in (previous, current))
    require(
        old["base"] == new["base"]
        and old["profiles"]["base"] == new["profiles"]["base"]
        and old["cases"] == new["cases"],
        "different control or prompts",
    )
    a, b = panel(previous), panel(current)
    require(all(a["rows"][0][k] == b["rows"][0][k] for k in ENV), "different runtime")
    require(
        not {x["trace_ref"] for x in a["rows"]}.intersection(
            x["trace_ref"] for x in b["rows"]
        ),
        "reused traces across rounds",
    )
    index = {(x["arm"], x["case"]): x for x in a["rows"]}
    changes = []
    for x in b["rows"]:
        before = index[x["arm"], x["case"]]
        if before["activated"] != x["activated"]:
            changes.append(
                dict(
                    arm=x["arm"],
                    case=x["case"],
                    before=before["activated"],
                    after=x["activated"],
                )
            )
    return dict(
        previous=a["summary"],
        current=b["summary"],
        route_changes=changes,
        same_candidate=old["profiles"]["candidate"] == new["profiles"]["candidate"],
        independently_verified=False,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--previous", type=Path)
    mode.add_argument("--reviewed", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            (
                compare(args.previous, args.root)
                if args.previous
                else panel(args.root, args.reviewed)
            ),
            ensure_ascii=False,
            indent=2,
        )
    )
