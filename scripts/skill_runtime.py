"""Read-only dependency and execution checks. No business authorization."""

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOV = "governance/interaction/interaction-governance.md"
LINK = re.compile(r"\[[^]]+\]\(([^)]+)\)")


def registry(root=ROOT):
    def load(name, key):
        return json.loads((root / "governance" / name).read_text())[key]

    entries = load("domain-architecture-registry.json", "domains") + load(
        "foundation-capability-registry.json", "foundations"
    )
    return {x["runtime_prefix"]: x.get("skill") or x["name"] for x in entries}


def dependencies(entry, root=ROOT):
    """Resolve the skill *before* joining .., including for symlink installations."""
    root = root.resolve(strict=True)
    directory = entry.resolve(strict=True)
    if directory != root / entry.name or entry.name not in registry(root).values():
        raise ValueError(f"wrong skill target: {entry}")
    paths = [
        directory / "SKILL.md",
        directory / "agents/openai.yaml",
        root / GOV,
        root / "governance/load_materials.py",
        root / "governance/materials.json",
        root / "governance/interaction/operator-delivery.md",
    ]
    for target in LINK.findall(paths[0].read_text()):
        local = target.split("#", 1)[0]
        if local and "://" not in local:
            paths.append(directory / local)
    for ref in re.findall(r"head -25 (references/[-a-z0-9.]+)", paths[0].read_text()):
        paths.append(directory / ref)
    result = {}
    for path in paths:
        resolved = path.resolve(strict=True)
        relative = str(resolved.relative_to(root))
        if resolved.is_file():
            content = resolved.read_bytes()
            if not content.strip():
                raise ValueError(f"empty dependency: {relative}")
            result[relative] = hashlib.sha256(content).hexdigest()
        elif not resolved.is_dir():
            raise ValueError(f"unreadable dependency: {relative}")
    return result


def required_entries(owners):
    """Declare action and binding constraints separately, before looking at traces."""
    if (
        not isinstance(owners, list)
        or not owners
        or not all(isinstance(x, str) for x in owners)
    ):
        raise ValueError("explicit owners required")
    # An operating action and its constraints can arrive as stable decision types.
    catalog = json.loads(
        (ROOT / "governance/domain-architecture-registry.json").read_text()
    )
    routes = {}
    for domain in catalog["domains"]:
        for kind in domain["owned_decision_types"]:
            if kind in routes:
                raise ValueError("ambiguous decision type: " + kind)
            routes[kind] = domain["runtime_prefix"]
    selected = {routes.get(owner, owner) for owner in owners}
    if len(set(owners)) != len(owners) or selected - registry().keys():
        raise ValueError("unknown or duplicate owner")
    if len(selected - {"COPO", "LCCA", "ECAE"}) > 1:
        selected.add("COPO")
    return selected


def evidence(events, owners):
    """Conservative read evidence for the current checkout, not proof of comprehension."""
    from audit_codex_panel import observe

    names = registry()
    expected = required_entries(owners)
    reads = observe(events, {code: {"skill": name} for code, name in names.items()})
    materials = {}
    governance = []
    policy = (ROOT / GOV).read_text().splitlines()
    for event in events:
        item = event.get("item", {})
        if (
            event["type"] != "item.completed"
            or item.get("type") != "command_execution"
            or item.get("exit_code") != 0
        ):
            continue
        output = item["aggregated_output"]
        if "\n".join(policy[:6]) in output:
            governance.append(item["id"])
        for code in expected:
            directory = ROOT / names[code]
            entry = (directory / "SKILL.md").read_text()
            for ref in re.findall(r"head -25 (references/[-a-z0-9.]+)", entry):
                document = (directory / ref).read_text()
                prefix = "\n".join(document.splitlines()[:5])
                if prefix and prefix in output and not re.search(r"No such file|no matches found|Permission denied",output):
                    materials[code] = dict(
                        item=item["id"],
                        reference=ref,
                        excerpt_hash=hashlib.sha256(prefix.encode()).hexdigest(),
                    )
    reads.update(
        materials=sorted(materials),
        material_items=materials,
        governance_read=bool(governance),
        policy_excerpt_items=governance,
    )
    return reads


def task_entries(owners, calculations):
    from run_starter import TASKS

    expected = required_entries(owners)
    for task in calculations:
        if task in TASKS:
            expected.update(TASKS[task][1])
    return required_entries(sorted(expected))


def check_execution(owners, observed, *, calculations, receipts):
    """Sidecar check for a declared task, independent of COPO's signed decision gate."""
    from run_starter import TASKS, digest, run

    if not isinstance(calculations, dict) or not isinstance(receipts, dict):
        raise ValueError("declare calculations and their receipts separately")
    if set(receipts) - calculations.keys():
        raise ValueError("unexpected calculation")
    expected = task_entries(owners, calculations)
    errors = []
    if observed.get("governance_read") is not True:
        errors.append("governance_unconfirmed")
    for key in ("activated", "materials"):
        seen = observed.get(key, [])
        if not isinstance(seen, list) or not all(isinstance(x, str) for x in seen):
            raise ValueError(key)
        errors.extend(f"{key}_missing:{x}" for x in sorted(expected.difference(seen)))
    verified = {}
    for task, payload in calculations.items():
        if task not in TASKS or TASKS[task][1][0] not in expected:
            errors.append("unsupported_or_unowned:" + task)
            continue
        receipt = receipts.get(task)
        if not isinstance(receipt, dict):
            errors.append("missing_result:" + task)
            continue
        # Invoke only the repository allowlist, never a command supplied in the trace.
        fresh = run(task, payload)
        if fresh["status"] != "proposed" or digest(fresh) != digest(receipt):
            errors.append("replay_mismatch:" + task)
        else:
            verified[task] = {
                k: fresh[k]
                for k in ("model", "input_hash", "model_hash", "calculation_hash")
            }
    return dict(
        required=sorted(expected),
        errors=errors,
        replayed=verified,
        status="blocked" if errors else "evidence_consistent",
        external_write=False,
        production_ready=False,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--events", type=Path, required=True)
    args = parser.parse_args()
    request = json.loads(args.request.read_text())
    events = [json.loads(line) for line in args.events.read_text().splitlines()]
    if (
        set(request) != {"owners", "calculations", "receipts", "trace_ref"}
        or not events
        or not request["trace_ref"]
        or events[0].get("thread_id") != request["trace_ref"]
        or [e["type"] for e in events if e["type"].startswith(("thread.", "turn."))]
        != ["thread.started", "turn.started", "turn.completed"]
    ):
        parser.error("expected a single completed trace for this request")
    trace_ref = request.pop("trace_ref")
    expected = task_entries(request["owners"], request["calculations"])
    observed = evidence(events, sorted(expected))
    decision = check_execution(observed=observed, **request)
    decision.update(trace_ref=trace_ref, observed=observed)
    print(json.dumps(decision, indent=2))
    raise SystemExit(2 if decision["errors"] else 0)
