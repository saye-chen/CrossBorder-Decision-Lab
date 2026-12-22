"""Offline professional coverage. A verified transcript never grants business approval."""

import sys, json, re, ast
from pathlib import Path
from skill_runtime import ROOT, registry, required_entries
from run_starter import digest
from execute_case import receipt, OWNERS

sys.path.insert(0, str(ROOT / "governance"))
from load_materials import packet, catalog, source
from method_reading import passages
from domain_plan import WORK, chapter, dispatch
from execute_case import save


def identify(path):
    body = source(path)
    row = dict(path=path, content=digest(body))
    if path.endswith(".md"):
        row.update(role="reference", sections=re.findall(r"(?m)^#{1,4} (.+)$", body))
    else:
        module = ast.parse(body)
        name = Path(path).stem
        role = next(
            (
                kind
                for prefix, kind in [
                    ("test", "test"),
                    ("validate", "validator"),
                    ("build", "builder"),
                    ("audit", "audit"),
                ]
                if name.startswith(prefix)
            ),
            "candidate",
        )
        row.update(
            role=role,
            entry_points=[
                n.name
                for n in module.body
                if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")
            ],
            executable=False,
        )
    return row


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
            ),
        )
        row = rows[code]
        row["assets"] = [identify(rel) for rel in row["documents"] + row["scripts"]]
        row["workflow"] = dict(section=WORK[code], content=digest(chapter(code)))
        row["tasks"] = sorted(t for t, owners in OWNERS.items() if code in owners)
    return rows


def coverage(events, owners, case=None):
    codes = required_entries(owners)
    if case:
        codes = required_entries(sorted(codes | set(OWNERS[case["task"]])))
    parts = packet(sorted(codes))
    for code in codes:
        parts[code] = parts[code].split("\n", 2)[2]
    methods = {code: chapter(code).split("\n", 1)[1] for code in codes}
    applied = {}
    seen = {}
    fragments = {}
    partial = set()
    errors = []
    proof = []
    specialized = passages(case["task"], sorted(codes)) if case else {}
    deep = {}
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
        for code, section in specialized.items():
            if section in text:
                deep.setdefault(code, dict(event=i["id"], content=digest(section)))
        for code, method in methods.items():
            if method in text:
                # A later reread must not move the first complete, pinned proof.
                applied.setdefault(code, dict(event=i["id"], content=digest(method)))
        for k, body in parts.items():
            if body in text:
                seen.setdefault(k, dict(event=i["id"], content=digest(body)))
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
        methods=applied,
        specialized=deep,
        partial=sorted(partial - seen.keys()),
        missing=sorted(parts.keys() - seen.keys()),
        warnings=errors,
        calculation=proof,
        case_hash=digest(case) if case and proof else None,
    )


def _coordination_kernel():
    """Load the existing COPO validator, not an authority supplied by the request."""
    from importlib.util import module_from_spec, spec_from_file_location

    path = ROOT / "cross-domain-operating-posture-orchestration/scripts/copo.py"
    spec = spec_from_file_location("_professional_review_copo", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def coordination_reference(scope, route, conclusions):
    """Reference that the established ERDG ledger must bind via owner receipts."""
    return "coordination-review:" + digest(
        dict(
            version=1,
            use="read_only_coordination_review",
            scope=scope,
            route=route,
            conclusions=conclusions,
            external_write=False,
        )
    )


def _coordination_proof(copo, proof, scope_ref, cycle_id, now):
    required = {"scope", "route", "conclusions", "receipts", "trusted_ledger"}
    if not isinstance(proof, dict) or set(proof) != required:
        raise ValueError("structured upstream proof required")
    scope, route = proof["scope"], proof["route"]
    copo.validate_scope(scope)
    copo.validate_schema_payload("scenario-route.schema.json", route)
    copo.validate_canonical_route(route)
    if (
        scope_ref != scope["scope_id"]
        or cycle_id != scope["cycle_id"]
        or scope_ref != route["scope_ref"]
        or scope["data_quality"]["authorization"] != "authorized"
        or scope["data_quality"]["freshness"] != "current"
    ):
        raise ValueError("upstream scope, cycle, access or freshness mismatch")
    current = copo.parse_time(now, "now")
    window = scope["time"]
    if not (
        copo.parse_time(window["as_of_time"], "scope.as_of_time")
        <= current
        < copo.parse_time(window["decision_valid_until"], "scope.decision_valid_until")
    ):
        raise ValueError("outside upstream scope validity")
    conclusions = proof["conclusions"]
    receipts = proof["receipts"]
    if not isinstance(conclusions, dict) or not isinstance(receipts, list):
        raise ValueError("conclusions and receipts must be structured")
    owners = set(conclusions)
    if not set(route["required_owners"]).issubset(owners):
        raise ValueError("missing required upstream conclusions")
    if not owners <= set(route["required_owners"] + route["conditional_owners"]):
        raise ValueError("unexpected upstream owner")
    deps = route["dependencies"]
    if any(owner not in deps or not set(deps[owner]) <= owners for owner in owners):
        raise ValueError("upstream dependencies unresolved in authoritative route")
    if any(
        not isinstance(row, dict)
        or set(row) != {"conclusion_ref", "summary", "claims"}
        or any(
            not isinstance(row[key], str)
            or not row[key].strip()
            or row[key] != row[key].strip()
            for key in ("conclusion_ref", "summary")
        )
        or not isinstance(row["claims"], dict)
        or any(
            not isinstance(claim, str)
            or not claim.strip()
            or claim != claim.strip()
            or type(value) not in (bool, str, int, float)
            for claim, value in row["claims"].items()
        )
        for row in conclusions.values()
    ):
        raise ValueError("upstream conclusion payload invalid")
    refs = {owner: row["conclusion_ref"] for owner, row in conclusions.items()}
    if len(set(refs.values())) != len(refs):
        raise ValueError("duplicate upstream conclusion ref")
    request_ref = coordination_reference(scope, route, conclusions)
    entries = copo.validate_trusted_ledger(
        proof["trusted_ledger"], cycle_id, scope_ref, now
    )
    verified, receipt_ids = set(), set()
    for row in receipts:
        if not isinstance(row, dict):
            raise ValueError("invalid upstream receipt")
        owner = row.get("owner")
        entry = entries.get(owner)
        receipt_id = row.get("receipt_id")
        if (
            owner not in owners
            or owner in verified
            or not entry
            or receipt_id in receipt_ids
            or row.get("request_ref") != request_ref
            or row.get("packet_version") != entry["packet_version"]
        ):
            raise ValueError("receipt does not uniquely bind this request and owner")
        expected = dict(
            owner=owner,
            cycle_id=cycle_id,
            scope_ref=scope_ref,
            owner_authority=entry["owner_authority"],
            packet_version=entry["packet_version"],
            packet_hash=entry["packet_hash"],
        )
        if (
            copo.validate_receipt(row, expected, now) != "accepted"
            or "approved_action_sequencing" not in row["allowed_uses"]
            or refs[owner] not in row["accepted_fields"]
        ):
            raise ValueError("receipt does not permit sequencing this conclusion")
        verified.add(owner)
        receipt_ids.add(receipt_id)
    if verified != owners:
        raise ValueError("missing a conclusion-bound owner receipt")

    # Only compare explicitly shared claim keys. No semantic inference or arbitration.
    by_claim = {}
    for owner, row in conclusions.items():
        for key, value in row["claims"].items():
            by_claim.setdefault(key, {})[owner] = value
    conflicts = []
    for key, claims in sorted(by_claim.items()):
        values = list(claims.values())
        if any(
            (type(value) is bool) != (type(values[0]) is bool) or value != values[0]
            for value in values[1:]
        ):
            conflicts.append(
                dict(
                    claim_ref=key,
                    conclusion_refs=[refs[owner] for owner in sorted(claims)],
                    state="potential_conflict",
                )
            )
    return dict(
        stage_order=copo.topological_order({owner: deps[owner] for owner in owners}),
        conclusion_refs=refs,
        conflicts=conflicts,
        declared_scope_conflicts=scope["data_quality"]["conflicts"],
        conflict_coverage="explicit_shared_claim_keys_and_declared_scope_conflicts_only",
        upstream_reference=request_ref,
    )


def coordination_review(events, proof=None, *, scope_ref=None, cycle_id=None, now=None):
    """R14: inspect existing conclusions without producing action approval or writes.

    `scope_ref` and `cycle_id` are independent operator expectations, not inferred
    from proof. `now` is a trusted operator clock (current UTC by default).
    Material output is observed, not attested model comprehension.
    """
    from datetime import datetime, timezone

    event_error = False
    try:
        if not isinstance(events, list):
            raise ValueError("events must be supplied as a list")
        observed = coverage(events, ["COPO"])
        materials_ok = not observed["missing"] and "COPO" in observed["methods"]
    except (ValueError, KeyError, TypeError, AttributeError):
        event_error, materials_ok = True, False
    out = dict(
        status="blocked",
        mode="read_only_coordination_review",
        material_observed=materials_ok,
        model_read_verified=False,
        upstream_verified=False,
        stage_order=[],
        conflicts=[],
        issues=[],
        external_write=False,
        production_ready=False,
    )
    if not materials_ok:
        out["issues"].append(
            "copo_material_events_invalid"
            if event_error
            else "copo_material_or_workflow_incomplete"
        )
    if proof is None:
        out["issues"].append("upstream_proof_missing")
    elif not all(
        isinstance(ref, str) and ref.strip() == ref and ref
        for ref in (scope_ref, cycle_id)
    ):
        out["issues"].append("independent_scope_and_cycle_required")
    if out["issues"]:
        return out

    try:
        copo = _coordination_kernel()
    except (OSError, ImportError):
        out["issues"].append("copo_validator_unavailable")
        return out
    try:
        details = _coordination_proof(
            copo,
            proof,
            scope_ref,
            cycle_id,
            now if now is not None else datetime.now(timezone.utc).isoformat(),
        )
    except copo.CopoError as exc:
        out["issues"].append(exc.code)
    except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
        out["issues"].append("upstream_proof_invalid_or_unbound")
    else:
        out.update(details, status="review_required", upstream_verified=True)
    return out


def review(owners, scope, observed, results, case=None, *, material_codes=None):
    expected = required_entries(owners) - {"COPO"}
    if material_codes is None:
        if case:
            expected.update(OWNERS[case["task"]])
        needed = required_entries(sorted(expected)) if expected else set()
    else:
        needed = required_entries(material_codes)
        if not expected <= needed:
            raise ValueError("decision owners must have material coverage")
    issues = []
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
    if len({str(row.get("version", "")).strip() for row in results.values()}) != 1:
        issues.append("mixed_versions")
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


def handoff(case, question, scope, version, events, results, limits, target, extra=()):
    """Rebuild from raw evidence. No self-reported trace or production sign-off."""
    route = dispatch(case["task"], question, OWNERS[case["task"]], extra)
    codes = route["materials"]
    observed = coverage(events, codes, case)
    gate = review(route["owners"], scope, observed, results, case, material_codes=codes)
    issues = gate["issues"]
    if set(observed["specialized"]) != set(codes):
        issues.append("specialized")
    # Resolve event order from the actual transcript, never from lexical item IDs.
    ids = [
        e["item"]["id"]
        for e in events
        if e.get("type") == "item.completed"
        and e.get("item", {}).get("type") == "command_execution"
    ]
    order = {key: i for i, key in enumerate(ids)}
    if len(order) != len(ids) or any(
        not isinstance(k, str) or not k.strip() for k in ids
    ):
        issues.append("event_identity")
    reads = [
        row["event"]
        for part in ("full", "methods", "specialized")
        for code, row in observed[part].items()
        if part != "methods" or code in route["owners"]
    ]
    last = max((order[k[-1] if isinstance(k, list) else k] for k in reads), default=-1)
    if not any(order[k] > last for k in observed["calculation"]):
        issues.append("recompute_after_read")
    if (
        not isinstance(version, str)
        or not version.strip()
        or not isinstance(scope, str)
        or not scope.strip()
    ):
        issues.append("identity")
    calc = receipt(case)
    metrics = calc["result"].get("metrics", calc["result"])
    if metrics.get("decision") == "blocked" or metrics.get("status") == "provisional":
        issues.append("model_hold")
    if metrics.get("decision_hint") == "STOP":
        issues.append("margin_hold")
    if metrics.get("first_below_floor") is not None:
        issues.append("stockout_risk")
    for code in route["owners"]:
        method = observed["methods"].get(code)
        if not method:
            issues.append("workflow:" + code)
        if code == "COPO":
            continue
        row = results.get(code, {})
        if row.get("version") != version or row.get("input_hash") != calc["input_hash"]:
            issues.append("snapshot:" + code)
        if (
            not method
            or row.get("method_hash") != method["content"]
            or not isinstance(row.get("application"), str)
            or not row["application"].strip()
            or row.get("metric") not in metrics
            or digest(row.get("value")) != digest(metrics.get(row.get("metric")))
        ):
            issues.append("method:" + code)
    if set(limits) != {"cash_minor", "units", "admission", "quality"}:
        issues.append("limits")
    for k in ("admission", "quality"):
        if limits.get(k) is not True:
            issues.append(k)
    for k in ("cash_minor", "units"):
        pair = limits.get(k)
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or not all(type(x) is int and x >= 0 for x in pair)
            or pair[0] > pair[1]
        ):
            issues.append(k)
        elif (
            k == "units"
            and "final_order_qty" in metrics
            and pair[0] != metrics["final_order_qty"]
        ):
            issues.append("quantity_mismatch")
    if issues:
        gate["status"] = "blocked"
    evidence = dict(
        case=case,
        question=question,
        route=route,
        scope=scope,
        version=version,
        observed=observed,
        events_hash=digest(events),
        results=results,
        limits=limits,
        receipt=calc,
        gate=gate,
    )
    save(target, dict(evidence=evidence, checksum=digest(evidence)))
    return gate


if __name__ == "__main__":
    print(json.dumps(inventory(), ensure_ascii=False, indent=2))
