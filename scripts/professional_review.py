"""Offline professional coverage. A verified transcript never grants business approval."""

import sys, json, re
from pathlib import Path
from skill_runtime import ROOT, registry, required_entries
from run_starter import digest
from execute_case import receipt, OWNERS

sys.path.insert(0, str(ROOT / "governance"))
from load_materials import packet, catalog


def inventory():
    rows = {}
    for code, name in registry().items():
        root = ROOT / name
        spec = catalog()[code]
        if not spec["path"].startswith(name + "/references/"):
            raise ValueError(code)
        packet([code])
        rows[code] = dict(
            **spec,
            documents=sorted(
                str(p.relative_to(ROOT)) for p in (root / "references").rglob("*.md")
            ),
            scripts=sorted(
                str(p.relative_to(ROOT)) for p in (root / "scripts").rglob("*.py")
            )
        )
    return rows


def coverage(events, owners, case=None):
    codes = required_entries(owners)
    if case:
        codes = required_entries(sorted(codes | set(OWNERS[case["task"]])))
    parts = packet(sorted(codes))
    for code in codes:
        parts[code] = parts[code].split("\n", 2)[2]
    seen = {}
    fragments = {}
    partial = set()
    errors = []
    proof = []
    for event in events:
        i = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or i.get("type") != "command_execution"
        ):
            continue
        text = i["aggregated_output"]
        if i["exit_code"] != 0 or re.search(
            "No such file|no matches found|Permission denied|Traceback \\(most recent call last",
            text,
        ):
            errors.append(i["id"])
            continue
        for k, body in parts.items():
            if body in text:
                seen[k] = dict(event=i["id"], content=digest(body))
            elif k not in seen:
                # Accept contiguous, ordered, unaltered line segments only.
                prefix, ids = fragments.get(k, ("", []))
                piece = text.rstrip("\n")
                if piece and (body + "\n").startswith(prefix + piece + "\n"):
                    prefix += piece + "\n"
                    ids = ids + [i["id"]]
                    fragments[k] = (prefix, ids)
                    if prefix == body + "\n":
                        seen[k] = dict(event=ids, content=digest(body))
                if prefix or "\n".join(body.splitlines()[:5]) in text:
                    partial.add(k)
        if case and "execute_case.py" in i["command"]:
            for line in text.splitlines():
                try:
                    value = json.loads(line)
                except ValueError:
                    continue
                if (
                    isinstance(value, dict)
                    and value.get("status") == "review_required"
                    and digest(value) == digest(receipt(case))
                ):
                    proof.append(i["id"])
    return dict(
        full=seen,
        partial=sorted(partial - seen.keys()),
        missing=sorted(parts.keys() - seen.keys()),
        warnings=errors,
        calculation=proof,
        case_hash=digest(case) if case and proof else None,
    )


def review(owners, scope, observed, results, case=None):
    expected = required_entries(owners) - {"COPO"}
    if case:
        expected.update(OWNERS[case["task"]])
    issues = []
    needed = required_entries(sorted(expected)) if expected else set()
    if any(
        observed.get("full", {}).get(k, {}).get("content")
        != digest(v if k == "policy" else v.split("\n", 2)[2])
        for k, v in (packet(sorted(needed)).items() if needed else [])
    ):
        issues.append("stale")
    if not scope or not expected or set(results) != expected:
        issues.append("scope")
    if case and (
        not observed["calculation"] or observed.get("case_hash") != digest(case)
    ):
        issues.append("calculation")
    if observed["missing"] or not set(expected | {"policy"}).issubset(observed["full"]):
        issues.append("materials")
    for k in sorted(expected):
        row = results.get(k, {})
        if (
            row.get("scope") != scope
            or row.get("material") != observed["full"].get(k, {}).get("content")
            or not all(
                isinstance(row.get(field), str) and row[field].strip()
                for field in (
                    "conclusion",
                    "constraint",
                    "evidence",
                    "recovery",
                    "version",
                )
            )
        ):
            issues.append("incomplete:" + k)
        if row.get("state") != "verified" or row.get("conflict") is not False:
            issues.append("hold:" + k)
    return dict(
        status="blocked" if issues else "review_required",
        issues=issues,
        external_write=False,
        production_ready=False,
    )


if __name__ == "__main__":
    print(json.dumps(inventory(), ensure_ascii=False, indent=2))
