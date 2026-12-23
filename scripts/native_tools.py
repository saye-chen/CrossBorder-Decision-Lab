"""Read-only adapter for explicitly registered domain calculators on synthetic inputs.

The caller selects a stable owner/module/method key, never a path or a command.
Each call gets a fresh interpreter so identically named domain imports stay local.
"""

import argparse
import ast
import csv
import inspect
import json
import os
import subprocess
import sys
import tempfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from execute_case import ROOT, save, unique
from ledger_evidence import check
from qualify_assets import ROLES
from run_starter import digest
from skill_runtime import registry

# A method is callable only when both its module and method are declared.
DEFAULT = {
    "ECAE": "@stem",
    "LIFD": "run",
    "MBCM": "calculate",
    "PLCO": "evaluate",
    "CIM": "@json",
    "CIG": "@json",
}
METHODS = {
    "AAMO": {
        "aamo_statistics": "mean variance covariance ols project_simplex normal_cdf",
        "ad_economics": "calculate",
        "allocate_budget": "allocate",
        "design_incrementality_experiment": "design",
        "estimate_causal_incrementality": "estimate",
        "estimate_media_response": "fit",
        "evaluate_incrementality": "evaluate",
        "marginal_analysis": "analyze",
        "mature_profit": "restate",
    },
    "CIDM": {
        "analyze_report_delta": "analyze",
        "analyze_voc": "analyze",
        "candidate_funnel": "transition compile_handoff",
        "comprehension_test_scorer": "score",
        "evaluate_experiment": "evaluate",
        "opportunity_models": "evaluate",
        "opportunity_signal_engine": "@stdin",
        "opportunity_signals": "prefilter evidence_quality_gate recovery_priority compose_playbook",
        "portfolio_break_even": "calculate",
        "portfolio_selector": "select",
        "profit_model": "@profit",
        "reverse_funnel": "reverse",
        "score_engine": "evaluate_score",
    },
    "CIM": {"compare_snapshots": "@pair", "evaluate_competitive_decision": "evaluate"},
    "CIG": {
        **{
            k: "@csv"
            for k in [
                "analyze_cohort_retention",
                "analyze_lifecycle_transitions",
                "evaluate_growth_governance",
                "evaluate_uplift_ranking",
                "reconcile_customer_revenue",
            ]
        },
        "evaluate_growth_decision": "evaluate",
    },
    "CAPM": {
        "affiliate_order_reconciliation": "reconcile reconcile_touchpoints",
        "evaluate_capm_decision": "evaluate",
        "operating_models": "creator_ltv rights_commercial_feasibility sample_loss workforce_productivity",
        "partnership_economics": "commission_ceiling fixed_fee_ceiling partnership_return program_profit",
        "portfolio_concentration": "calculate calculate_multi_basis",
        "reverse_funnel": "calculate",
    },
    "LTMA": {
        "decision_engine": "evaluate_gate impact_closure validate_incident_transition",
        "evaluate_professional_domains": "assess_claim assess_claim_context assess_transaction_chain certificate_coverage evaluate_coverage route_assessment screen_compliance_matrix",
    },
    "LCCA": {
        "convert_quantity": "convert",
        "evaluate_comparability": "evaluate",
        "evaluate_dynamic_fact": "evaluate",
        "evaluate_migration": "evaluate",
        "grade_transferability": "grade",
    },
    "MBCM": {"evaluate_marketing_decision": "evaluate"},
    "PLCO": {
        "calculate_recoverable_value": "calculate",
        "check_cross_layer_consistency": "check",
        "compare_page_versions": "compare",
        "rank_repair_actions": "rank",
    },
    "PPFC": {
        "calculate_dynamic_freight": "calculate",
        "calculate_fx_cash_bridge": "calculate",
        "calculate_incremental_economics": "calculate",
        "calculate_pricing_economics": "calculate_scenario solve_target",
        "compute_parameter_change_impact": "compute",
        "evaluate_business_model_scenario": "b2b_terms bundle_incremental cac_boundaries causal_ceiling joint_stress marginal_scale net_recovery_value preorder_gate spreadsheet_value subscription_economics",
        "evaluate_mixed_batch_scenario": "evaluate",
        "evaluate_platform_pricing_games": "amazon_buy_box_and_fair_pricing_guard temu_shein_supply_floor",
        "reconcile_economic_ledger": "reconcile",
        "resolve_dynamic_parameters": "resolve",
        "route_pricing_model": "route",
    },
    "PIPM": {
        "compute_decision_impact_closure": "compute",
        "compute_product_change_impact": "compute",
        "evaluate_product_models": "evaluate",
    },
    "SPPQ": {
        "advanced_quality_models": "anova_grr sampling_plan_lookup weibull_rank_fit western_electric",
        "decision_engines": "decide",
        "evaluate_sppq_models": "@stdin",
    },
    "VLB": {"score_video": "compute_score", "unit_economics": "@video"},
}


def tools():
    folders = registry()
    for owner, roles in ROLES.items():
        for stem in roles.get("analysis", "").split():
            methods = (
                METHODS.get(owner, {})
                .get(stem, DEFAULT.get(owner, ""))
                .replace("@stem", stem)
            )
            check(methods, "missing binding " + stem)
            path = ROOT / folders[owner] / "scripts" / (stem + ".py")
            check(path.resolve(strict=True) == path, "redirected model")
            for method in methods.split():
                key = ".".join(
                    (owner, stem, method if not method.startswith("@") else "run")
                )
                yield key, (path, method)


def contracts():
    result = {}
    for key, (path, method) in tools():
        tree = ast.parse(path.read_text())
        funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        name = method if not method.startswith("@") else "main"
        check(name in funcs and key not in result, "invalid binding " + key)
        shape = {
            "@pair": "previous, current",
            "@csv": "rows, as_of"
            if path.stem == "analyze_cohort_retention"
            else "rows",
            "@video": "options",
            "@json": "data",
            "@profit": "data",
            "@stdin": "data",
        }
        result[key] = {
            "source": str(path.relative_to(ROOT)),
            "source_hash": digest(path.read_text()),
            "parameters": shape.get(method, ast.unparse(funcs[name].args)),
            "synthetic_only": True,
            "external_write": False,
        }
    return result


def file_model(path, method, args):
    # All filenames and command options are owned by the adapter.
    src = Path("input.json")
    out = Path("output.json")
    argv = [sys.executable, "-B", str(path)]
    if method == "@pair":
        check(set(args) == {"previous", "current"}, "two snapshots required")
        for k in ("previous", "current"):
            f = Path(k + ".json")
            f.write_text(json.dumps(args[k], allow_nan=False))
            argv.extend(["--" + k, str(f)])
    elif method == "@csv":
        cohort = path.stem == "analyze_cohort_retention"
        check(set(args) == ({"rows", "as_of"} if cohort else {"rows"}), "row fields")
        rows = args["rows"]
        check(
            isinstance(rows, list)
            and rows
            and all(isinstance(r, dict) and r and set(r) == set(rows[0]) for r in rows),
            "uniform rows",
        )
        src = Path("rows.csv")
        with src.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        argv.extend(["--input", str(src)])
        if cohort:
            argv.extend(["--as-of", datetime.fromisoformat(args["as_of"]).isoformat()])
    else:
        check(set(args) == {"data"}, "native data required")
        src.write_text(json.dumps(args["data"], allow_nan=False))
        if method == "@profit":
            argv.append("--input-json")
        if method == "@json":
            argv.append("--input")
        argv.append(str(src))
    if method not in ("@stdin", "@profit"):
        argv.extend(["--output", str(out)])
    proc = subprocess.run(argv, capture_output=True, check=False, text=True, timeout=25)
    check(proc.returncode == 0, "native model rejected input: " + proc.stderr[-240:])
    return json.loads(
        out.read_text() if out.exists() else proc.stdout, object_pairs_hook=unique
    )


def invoke(key, args):
    import importlib.util

    path, method = dict(tools())[key]
    if method.startswith("@") and method != "@video":
        return file_model(path, method, args)
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    if method == "@video":
        check(set(args) == {"options"} and isinstance(args["options"], dict), "options")
        parser = module.build_parser()
        options = []
        for k, v in args["options"].items():
            action = next(a for a in parser._actions if a.dest == k and k != "help")
            flag = action.option_strings[0]
            if action.nargs == 0:
                check(type(v) is bool, "boolean required")
                if v:
                    options.append(flag)
            else:
                options.append(flag + "=" + str(v))
        return module.compute_unit_economics(parser.parse_args(options))
    if method == "evidence_quality_gate":
        args["as_of"] = date.fromisoformat(args["as_of"])
    if method == "screen_compliance_matrix":
        check(
            set(args) == {"d"} and args["d"].get("as_of_date"),
            "fixed matrix and explicit date required",
        )
    fn = getattr(module, method)
    inspect.signature(fn).bind(**args)
    return fn(**args)


def calculate(request):
    check(
        set(request) == {"id", "synthetic", "tool", "arguments"}
        and request["synthetic"] is True
        and isinstance(request["id"], str)
        and request["id"].strip()
        and isinstance(request["arguments"], dict),
        "invalid synthetic envelope",
    )
    key = request["tool"]
    path, _ = dict(tools())[key]
    command = [
        sys.executable,
        "-I",
        "-B",
        "-c",
        "import sys;sys.path.insert(0,sys.argv[1]);from native_tools import worker;worker()",
        str(ROOT / "scripts"),
    ]
    raw = json.dumps(request, allow_nan=False)
    with tempfile.TemporaryDirectory() as tmp:
        env = {
            "HOME": tmp,
            "TMPDIR": tmp,
            "PATH": os.defpath,
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        result = subprocess.run(
            command,
            input=raw,
            env=env,
            capture_output=True,
            check=False,
            text=True,
            cwd=tmp,
            timeout=35,
        )
    check(
        result.returncode == 0, "native rejection " + key + " " + result.stderr[-300:]
    )
    value = json.loads(result.stdout, object_pairs_hook=unique)
    check(value is not None, "missing output")
    blocked = has_block(value)
    return {
        "id": request["id"],
        "tool": key,
        "input_hash": digest(request),
        "model_hash": digest(
            {
                str(f.relative_to(ROOT)): digest(f.read_text())
                for f in [*sorted(path.parent.glob("*.py")), Path(__file__)]
            }
        ),
        "result": value,
        "result_hash": digest(value),
        "status": "blocked" if blocked else "review_required",
        "independent_review": False,
        "external_write": False,
        "production_ready": False,
    }


def has_block(value):
    if isinstance(value, list):
        return any(map(has_block, value))
    return isinstance(value, dict) and (
        any(map(has_block, value.values()))
        or str(value.get("status", "")).startswith("inconclusive")
        or value.get("decision") == "blocked"
        or value.get("status") in ("blocked", "invalid", "rejected", "provisional")
        or value.get("valid") is False
    )


def decimal_text(value):
    if isinstance(value, Decimal) and value.is_finite():
        return str(value)
    raise TypeError("unsupported native result")


def worker():
    data = json.load(sys.stdin, object_pairs_hook=unique)
    try:
        value = invoke(data["tool"], data["arguments"])
    except Exception as exc:
        if isinstance(getattr(exc, "code", None), str):
            print(exc.code, file=sys.stderr)
            sys.exit(2)
        raise
    print(json.dumps(value, allow_nan=False, default=decimal_text))


def verify(request, fresh, stored):
    check(
        set(stored) == {"request", "receipt"}
        and digest(stored["request"]) == digest(request),
        "input mismatch",
    )
    old = stored["receipt"]
    check(old["result_hash"] == digest(old["result"]), "invalid stored result")

    def comparable(row):
        if request["tool"] != "CIDM.candidate_funnel.transition":
            return digest(row)
        # The native transition appends its own wall-clock time. Keep the
        # original ledger intact and compare every other field exactly.
        copy = json.loads(json.dumps(row))
        stamp = copy["result"]["transition_ledger"][-1].pop("changed_at")
        check(datetime.fromisoformat(stamp).tzinfo is not None, "transition timestamp")
        copy.pop("result_hash")
        return digest(copy)

    check(comparable(old) == comparable(fresh), "native replay mismatch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("request", type=Path, nargs="?")
    parser.add_argument("--save", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if (args.save or args.verify) and not args.request:
        parser.error("request required")
    if not args.request:
        print(json.dumps(contracts(), ensure_ascii=False, indent=2))
        return 0
    try:
        request = json.loads(args.request.read_text(), object_pairs_hook=unique)
        result = calculate(request)
        if args.verify:
            stored = json.loads(args.verify.read_text(), object_pairs_hook=unique)
            verify(request, result, stored)
        if args.save:
            save(args.save, {"request": request, "receipt": result})
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        subprocess.TimeoutExpired,
        ArithmeticError,
    ) as exc:
        result = {"status": "blocked", "reason": str(exc), "external_write": False}
    print(json.dumps(result, ensure_ascii=False))
    return 2 if result["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
