"""Prepare a separate evidence bundle. Never alter or backfill a measured model trace."""

import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from professional_review import (
    chapter,
    packet,
    dispatch,
    coverage,
    coordination_review,
    receipt,
    OWNERS,
    digest,
    save,
    catalog,
)
from method_reading import passages
from execute_case import unique
from ledger_evidence import check, integer
from skill_runtime import required_entries
from run_starter import STAGES


def delay_bounds(case, delay, cash_units):
    """Known weekly window, whole pieces. Keep only verified, unrelated inbound."""
    check(case["task"] == "replenishment", "replenishment only")
    base = receipt(case)
    d = case["payload"]["data"]
    start = date.fromisoformat(d["order_date"])
    eta = start + timedelta(days=sum(integer(d[k]) for k in STAGES) + integer(delay))
    cap = min(integer(cash_units), integer(d["cash_capacity_units"]))
    pack = integer(d["case_pack"])
    maximum = min(int(base["result"]["metrics"]["final_order_qty"]), cap) // pack * pack
    if maximum < integer(d["moq"]):
        maximum = 0
    balance = integer(d["opening_available"])
    path = []
    removed = []
    for n, row in enumerate(d["timeline"], 1):
        check(row["period"] == f"week-{n}", "weekly buckets required")
        incoming = integer(row["eligible_arrival"])
        if incoming and not (
            row.get("receipt_type") == "existing_inbound"
            and row.get("receipt_verified") is True
            and row.get("receipt_ref")
            and row.get("sellable_date")
        ):
            removed.append(row["period"])
            incoming = 0
        balance += incoming - sum(
            integer(row[k]) for k in ("demand", "reservation", "expected_loss")
        )
        path.append(
            dict(
                period=row["period"],
                closing=balance,
                shortfall=max(0, integer(row["protection_floor"]) - balance),
            )
        )
    end = start + timedelta(days=7 * len(path) - 1)
    return dict(
        status="blocked",
        reason="rebuild demand, receipt and protection schedule before release",
        delay_days=delay,
        cash_capacity_units=cash_units,
        earliest_sellable=eta.isoformat(),
        known_through=end.isoformat(),
        days_beyond_window=max(0, (eta - end).days),
        excluded_arrivals=removed,
        capped_original_units=maximum,
        original_unfunded_units=max(
            0, int(base["result"]["metrics"]["final_order_qty"]) - cap
        ),
        path_without_new_order=path,
        new_protection_quantile=None,
        production_ready=False,
    )


def prepare(question, owners, case=None, shock=None):
    check(isinstance(question, str) and question.strip(), "question required")
    check(owners or case is not None, "declare owners or supply a case")
    declared = sorted(required_entries(owners)) if owners else []
    if case is not None:
        route = dispatch(case["task"], question, OWNERS[case["task"]], declared)
    else:
        route = dict(owners=declared, materials=declared, tools=[])
    packet_data = packet(route["materials"])
    sections = {c: chapter(c) for c in route["materials"]}
    jobs = {
        c: dict(
            duty=catalog()[c]["duty"],
            method_hash=digest(sections[c].split("\n", 1)[1]),
            state="awaiting_owner",
            conclusion=None,
        )
        for c in route["owners"]
        if c != "COPO"
    }
    record = dict(
        question=question,
        route=route,
        case=case,
        materials=packet_data,
        workflows=sections,
        assignments=jobs,
        status="blocked",
        model_read_verified=False,
        external_write=False,
        production_ready=False,
    )
    if case is not None:
        record["specialized"] = passages(case["task"], route["materials"])
        record["receipt"] = receipt(case)
    if shock is not None:
        check(
            case is not None and set(shock) == {"delay", "cash_units"},
            "delay scenario fields",
        )
        record["stress"] = delay_bounds(case, **shock)
    return dict(record=record, checksum=digest(record))


def _revised_schedule(case, revised, shock, bounds):
    """Freeze business scope and old demand while applying the stated shock."""
    original, candidate = case["payload"], revised["payload"]
    check(
        revised["id"] != case["id"]
        and revised["task"] == case["task"]
        and original.keys() == candidate.keys()
        and all(original[k] == candidate[k] for k in original.keys() - {"data"}),
        "revised scope or case identity",
    )
    old, new = original["data"], candidate["data"]
    mutable = {"timeline", "cash_capacity_units", "production_days"}
    check(
        old.keys() == new.keys()
        and all(old[k] == new[k] for k in old.keys() - mutable)
        and new["production_days"] == old["production_days"] + shock["delay"]
        and new["cash_capacity_units"]
        == min(old["cash_capacity_units"], shock["cash_units"]),
        "revised values must apply exactly the declared shock",
    )
    rows = new["timeline"]
    check(len(rows) >= len(old["timeline"]), "revised timeline cannot discard history")
    protected = ("period", "demand", "reservation", "expected_loss", "protection_floor")
    for previous, current in zip(old["timeline"], rows):
        check(
            all(previous[k] == current[k] for k in protected),
            "revised timeline changed prior demand",
        )
        if (
            previous.get("receipt_type") == "existing_inbound"
            and previous.get("receipt_verified") is True
        ):
            fields = (
                "receipt_type",
                "receipt_verified",
                "receipt_ref",
                "sellable_date",
                "eligible_arrival",
            )
            check(
                all(previous.get(k) == current.get(k) for k in fields),
                "verified prior inbound changed",
            )

    readiness = receipt(revised)
    metrics = readiness["result"]["metrics"]
    eta = date.fromisoformat(bounds["earliest_sellable"])
    start = date.fromisoformat(new["order_date"])
    check(
        metrics["schedule"]["available_to_sell_date"] == eta.isoformat(),
        "revised ETA mismatch",
    )
    prior_inbound = {
        (row.get("receipt_ref"), row.get("sellable_date"), row["eligible_arrival"])
        for row in old["timeline"]
        if row.get("receipt_type") == "existing_inbound"
        and row.get("receipt_verified") is True
    }
    issues = []
    if metrics["decision"] != "pass":
        issues.append("revised_native_hold")
    if start + timedelta(days=7 * len(rows) - 1) < eta:
        issues.append("demand_horizon")
    balance, order_units = integer(new["opening_available"]), 0
    lowest = balance
    for n, row in enumerate(rows):
        check(row["period"] == f"week-{n + 1}", "weekly buckets required")
        used = sum(integer(row[k]) for k in ("demand", "reservation", "expected_loss"))
        # Within a week, consumption could precede receipts. Do not use the
        # closing balance as evidence that all orders can be served before ETA.
        balance -= used
        lowest = min(lowest, balance)
        if balance < integer(row["protection_floor"]):
            issues.append("intraperiod_floor:" + row["period"])
        arrival = integer(row["eligible_arrival"])
        if arrival:
            if row.get("receipt_verified") is not True or not row.get("receipt_ref"):
                issues.append("unverified_receipt:" + row["period"])
                continue
            if row.get("receipt_type") == "planned_order":
                order_units += arrival
            elif row.get("receipt_type") == "existing_inbound":
                ref = (row["receipt_ref"], row.get("sellable_date"), arrival)
                if ref not in prior_inbound:
                    issues.append("unbound_existing_inbound:" + row["period"])
                    continue
            else:
                issues.append("unknown_receipt_type:" + row["period"])
                continue
            balance += arrival
    if (
        order_units != metrics["final_order_qty"]
        or order_units > bounds["capped_original_units"]
    ):
        issues.append("unmatched_revised_quantity")
    return (
        readiness,
        issues,
        dict(
            LIFD={"minimum_pre_receipt_units": lowest},
            PPFC={
                "cash_capacity_units": new["cash_capacity_units"],
                "planned_units": order_units,
            },
            SPPQ={"earliest_sellable": eta.isoformat(), "planned_units": order_units},
        ),
    )


def replenishment_gate(
    question, case, shock, revised_case=None, events=(), results=None
):
    """Required read-only entry for the controlled replenishment workflow."""
    prepared = prepare(question, [], case, shock)["record"]
    baseline, bounds = prepared["receipt"], prepared["stress"]
    route = prepared["route"]
    required = set(route["owners"]) - {"COPO"}
    check(required == {"LIFD", "PPFC", "SPPQ"}, "unsupported replenishment scope")
    result = dict(
        route=route,
        baseline=baseline,
        bounds=bounds,
        revised=None,
        revised_input_hash=digest(revised_case) if revised_case is not None else None,
        review_slots={},
        status="blocked",
        issues=[],
        proposed_review_units=None,
        external_write=False,
        production_ready=False,
        independent_signoff=False,
    )
    if revised_case is None:
        result["issues"] = ["revised_schedule_missing"]
        if bounds["days_beyond_window"]:
            result["issues"].append("demand_horizon")
        return result
    try:
        scenario, issues, metrics = _revised_schedule(case, revised_case, shock, bounds)
    except ValueError as exc:
        result["issues"] = ["revised_input_invalid"]
        result["scenario_error"] = str(exc)
        return result
    result["revised"] = scenario
    first = coverage(events, route["materials"], case)
    second = coverage(events, route["materials"], revised_case)
    command_ids = [
        i["id"]
        for e in events
        if e.get("type") == "item.completed"
        and (i := e.get("item", {})).get("type") == "command_execution"
    ]
    check(len(command_ids) == len(set(command_ids)), "ambiguous command evidence")
    positions = {key: n for n, key in enumerate(command_ids)}
    ids = [e["event"] for e in first["full"].values()] + [
        e["event"] for e in first["methods"].values()
    ]
    material_ids = [
        value for ref in ids for value in (ref if isinstance(ref, list) else [ref])
    ]
    if first["missing"] or set(route["owners"]) - first["methods"].keys():
        issues.append("materials")
    last_read = max((positions[k] for k in material_ids), default=-1)
    base_steps = [
        positions[k] for k in first["calculation"] if positions[k] > last_read
    ]
    revised_steps = [positions[k] for k in second["calculation"]]
    if not base_steps or not any(n > min(base_steps) for n in revised_steps):
        issues.append("calculation_order")
    version = digest(
        dict(
            question=question,
            shock=shock,
            baseline=baseline,
            revised=scenario,
            materials=first["full"],
            workflows=first["methods"],
        )
    )
    slots = {
        k: dict(
            version=version,
            metrics=metrics[k],
            material=first["full"].get(k, {}).get("content"),
            workflow=first["methods"].get(k, {}).get("content"),
        )
        for k in sorted(required)
    }
    result["review_slots"] = slots
    rows = results or {}
    if set(rows) != required:
        issues.append("owner_receipts")
    for code, supplied in rows.items():
        if code not in slots or not isinstance(supplied, dict):
            issues.append("unexpected_owner")
            continue
        slot = slots[code]
        if (
            any(digest(supplied.get(k)) != digest(v) for k, v in slot.items())
            or not isinstance(supplied.get("reason"), str)
            or not supplied["reason"].strip()
            or supplied.get("conflict") is not False
        ):
            issues.append("owner_receipt:" + code)
    result["issues"] = issues
    if not issues:
        result["status"] = "review_required"
        result["proposed_review_units"] = metrics["PPFC"]["planned_units"]
    return result


def refund_gate(question, case, events=()):
    """Read-only refund reconciliation; do not silently absorb other owners."""
    check(case["task"] == "refund", "refund reconciliation only")
    route = dispatch(case["task"], question, OWNERS["refund"])
    result = dict(
        route=route,
        status="blocked",
        issues=[],
        receipt=None,
        external_write=False,
        production_ready=False,
        independent_signoff=False,
    )
    if route["owners"] != ["PPFC"]:
        result["issues"] = ["additional_owner_review_required"]
        return result
    observed = coverage(events, route["materials"], case)
    result["material_evidence"] = observed
    commands = [
        item["id"]
        for event in events
        if event.get("type") == "item.completed"
        and (item := event.get("item", {})).get("type") == "command_execution"
    ]
    check(len(set(commands)) == len(commands), "ambiguous command evidence")
    positions = {key: n for n, key in enumerate(commands)}
    covered = list(observed["full"].values()) + list(observed["methods"].values())
    material_ids = [
        key
        for e in covered
        for key in (e["event"] if isinstance(e["event"], list) else [e["event"]])
    ]
    valid_read = not observed["missing"] and "PPFC" in observed["methods"]
    if not valid_read:
        result["issues"].append("materials")
    last_read = max((positions[key] for key in material_ids), default=-1)
    if not any(positions[key] > last_read for key in observed["calculation"]):
        result["issues"].append("calculation_order")
    if not result["issues"]:
        result["receipt"] = receipt(case)
        result["status"] = "review_required"
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("request", type=Path)
    cli.add_argument("output", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--replenishment-gate", action="store_true")
    mode.add_argument("--refund-gate", action="store_true")
    mode.add_argument("--coordination-review", action="store_true")
    cli.add_argument("--scope-ref")
    cli.add_argument("--cycle-id")
    args = cli.parse_args()
    request = json.loads(args.request.read_text(), object_pairs_hook=unique)
    if (
        args.scope_ref is not None or args.cycle_id is not None
    ) and not args.coordination_review:
        cli.error("scope and cycle are only used by coordination review")
    if args.replenishment_gate:
        record = replenishment_gate(**request)
        bundle = dict(record=record, checksum=digest(record))
    elif args.refund_gate:
        record = refund_gate(**request)
        bundle = dict(record=record, checksum=digest(record))
    elif args.coordination_review:
        if (
            not isinstance(request, dict)
            or set(request) - {"events", "proof"}
            or "events" not in request
        ):
            cli.error("coordination request accepts only events and optional proof")
        record = coordination_review(
            **request, scope_ref=args.scope_ref, cycle_id=args.cycle_id
        )
        bundle = dict(record=record, checksum=digest(record))
    else:
        bundle = prepare(**request)
    save(args.output, bundle)
    print(json.dumps(bundle, ensure_ascii=False, allow_nan=False))
