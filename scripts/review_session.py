"""Offline post-session review. Never run observed commands or replace missing evidence."""

import argparse
import json
import tempfile
from pathlib import Path

from audit_codex_panel import observe
from execute_case import OWNERS, receipt, save, unique
from ledger_evidence import check
from professional_review import (
    chapter,
    coverage,
    digest,
    dispatch,
    handoff,
    packet,
    passages,
)
from skill_runtime import registry


def review_session(request, events, stored):
    case, question, version, scope = (
        request[k] for k in ("case", "question", "version", "scope")
    )
    check(
        all(isinstance(x, str) and x.strip() for x in (question, version, scope)),
        "session identity",
    )
    route = dispatch(
        case["task"],
        question,
        OWNERS[case["task"]],
        request.get("additional_owners", []),
    )
    owners = set(route["owners"]) - {"COPO"}
    needed = route["materials"]
    data = coverage(events, needed, case)
    actual = observe(events, {k: dict(skill=v) for k, v in registry().items()})
    opened = set(actual["activated"])
    issues = []
    if opened != set(route["owners"]):
        issues.append("entry_scope")
    calc = receipt(case)
    if digest(stored) != digest(dict(case=case, receipt=calc)):
        issues.append("saved_receipt")
    # Stage missing sections for a new turn. No synthetic command event is created.
    recovery = {}
    for code in needed:
        if (
            code in data["missing"]
            or "policy" in data["missing"]
            or code not in data["specialized"]
            or (code in route["owners"] and code not in data["methods"])
        ):
            recovery[code] = dict(
                core=packet([code]),
                specialized=passages(case["task"], [code])[code],
                workflow=chapter(code) if code in route["owners"] else None,
            )
    if recovery:
        issues.append("read_again_then_recalculate")
    snapshot = digest(
        dict(
            case=case,
            question=question,
            route=route,
            version=version,
            scope=scope,
            limits=request.get("limits", {}),
            receipt=calc,
        )
    )
    conclusions = request.get("results", {})
    seen = set()
    if set(conclusions) != owners:
        issues.append("owner_set")
    slots = {}
    for owner in sorted(owners):
        row = conclusions.get(owner, {})
        slots[owner] = dict(
            owner=owner,
            snapshot=snapshot,
            scope=scope,
            version=version,
            method_hash=data["methods"].get(owner, {}).get("content"),
            material=data["full"].get(owner, {}).get("content"),
            input_hash=calc["input_hash"],
            passage_hash=data["specialized"].get(owner, {}).get("content"),
        )
        if not row or any(
            row.get(k) != v or v is None for k, v in slots[owner].items()
        ):
            issues.append("binding:" + owner)
        actor = row.get("reviewer")
        if (
            not isinstance(actor, str)
            or not actor.strip()
            or actor.strip().casefold() in seen
        ):
            issues.append("reviewer:" + owner)
        else:
            seen.add(actor.strip().casefold())
        for key in ("counterevidence", "stop", "source_ref"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                issues.append(key + ":" + owner)
    with tempfile.TemporaryDirectory() as work:
        gate = handoff(
            case,
            question,
            scope,
            version,
            events,
            conclusions,
            request.get("limits", {}),
            Path(work) / "handoff.json",
            request.get("additional_owners", []),
        )
    issues.extend(gate["issues"])
    status = "blocked" if issues else "review_required"
    evidence = dict(
        status=status,
        issues=issues,
        route=route,
        opened=sorted(opened),
        recovery=recovery,
        slots=slots,
        snapshot=snapshot,
        request=request,
        observed=data,
        events_hash=digest(events),
        stored_hash=digest(stored),
        owner_signatures_verified=False,
        external_write=False,
        production_ready=False,
    )
    return dict(evidence=evidence, checksum=digest(evidence))


def load(file):
    return json.loads(file.read_text(), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser()
    for name in ("request", "events", "target"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--stored", type=Path)
    args = parser.parse_args()
    events = [
        json.loads(line, object_pairs_hook=unique)
        for line in args.events.read_text().splitlines()
    ]
    report = review_session(
        load(args.request), events, load(args.stored) if args.stored else None
    )
    save(args.target, report)
    print(
        json.dumps(
            {k: report["evidence"][k] for k in ("status", "issues")}, ensure_ascii=False
        )
    )
    return 2 if report["evidence"]["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
