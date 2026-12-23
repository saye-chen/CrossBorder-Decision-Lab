"""Check a completed isolated session against the host's original synthetic request."""

import argparse
import json
from pathlib import Path

from execute_case import receipt, save, unique
from ledger_evidence import check
from review_session import load, review_session
from run_starter import digest


def close(request, events, stored):
    case = request["case"]
    check(events and events[-1].get("type") == "turn.completed", "incomplete turn")
    check(
        sum(e.get("type") == "turn.completed" for e in events) == 1,
        "single turn required",
    )
    commands = [
        e["item"]
        for e in events
        if e.get("type") == "item.completed"
        and e.get("item", {}).get("type") == "command_execution"
    ]
    check(
        commands and len({c["id"] for c in commands}) == len(commands),
        "missing or duplicate command",
    )
    first = commands[0]
    check(
        first["exit_code"] == 0
        and "case.json" in first["command"]
        and digest(json.loads(first["aggregated_output"], object_pairs_hook=unique))
        == digest(case),
        "original input must be read first",
    )
    try:
        receipt(case)
    except (ValueError, KeyError, TypeError, IndexError, ArithmeticError) as exc:
        rejected = []
        for c in commands:
            if c["exit_code"] != 2 or "execute_case.py" not in c["command"]:
                continue
            try:
                rejection = json.loads(c["aggregated_output"], object_pairs_hook=unique)
            except ValueError:
                continue
            if rejection == {
                "status": "blocked",
                "reason": str(exc),
                "external_write": False,
            }:
                rejected.append({"command_id": c["id"], "raw": c["aggregated_output"]})
        check(
            rejected and stored is None,
            "missing matching rejection or unexpected receipt",
        )
        return {
            "technical": "rejection_verified",
            "rejections": rejected,
            "status": "blocked",
            "reason": str(exc),
            "events_hash": digest(events),
            "input_hash": digest(case),
            "external_write": False,
        }
    report = review_session(request, events, stored)
    evidence = report["evidence"]
    observed = evidence["observed"]
    positions = {c["id"]: n for n, c in enumerate(commands)}
    reads = set()
    for group in ("full", "methods", "specialized"):
        for data in observed[group].values():
            ref = data["event"]
            reads.update(ref if isinstance(ref, list) else [ref])
    order = bool(reads) and any(
        positions[k] > max(positions[i] for i in reads) for k in observed["calculation"]
    )
    ok = (
        order
        and not evidence["recovery"]
        and not {"entry_scope", "saved_receipt"}.intersection(evidence["issues"])
    )
    return {
        "technical": "verified" if ok else "blocked",
        "status": evidence["status"] if ok else "blocked",
        "report": report,
        "external_write": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "events", "target"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--stored", type=Path)
    args = parser.parse_args()
    try:
        events = [
            json.loads(line, object_pairs_hook=unique)
            for line in args.events.read_text().splitlines()
        ]
        result = close(
            load(args.request), events, load(args.stored) if args.stored else None
        )
    except (
        KeyError,
        TypeError,
        ValueError,
        IndexError,
        ArithmeticError,
        OSError,
    ) as exc:
        result = {
            "status": "blocked",
            "technical": "blocked",
            "reason": str(exc),
            "external_write": False,
        }
    save(args.target, result)
    print(json.dumps({k: result[k] for k in ("technical", "status")}))
    return 2 if result["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
