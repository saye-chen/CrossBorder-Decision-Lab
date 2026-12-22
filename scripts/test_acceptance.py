"""Cross-check quantitative outputs, constraints and deep reading on synthetic data."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from execute_case import OWNERS, ROOT, receipt, verify
from execution_benchmark import build
from professional_review import coverage, dispatch
from qualify_assets import catalog
from review_session import review_session
from session_intake import brief

from method_reading import DEFAULT, RULES, passages


def example(task, **data):
    return dict(id="simulation", synthetic=True, task=task, payload=data)


def forward():
    return example(
        "fx-forward",
        currency="CNY",
        as_of="2026-09-30",
        maturity="2026-11-30",
        principal_minor=7000,
        covered_minor=4200,
        book_rate="7",
        spot_rate="6.5",
        forward_rate="7.2",
        stress_rates=["6.4", "7.8"],
    )


def clusters():
    return example(
        "cluster-test",
        randomized=True,
        no_loss=True,
        independent=True,
        comparisons=3,
        arms={
            arm: [dict(id=arm + str(n), events=(n % 4) + v, n=10) for n in range(32)]
            for arm, v in (("control", 1), ("treated", 2))
        },
    )


def leaves(value):
    if isinstance(value, dict) and value:
        for k, v in value.items():
            for tail in leaves(v):
                yield [k, *tail]
    elif isinstance(value, list) and value:
        for i, v in enumerate(value):
            for tail in leaves(v):
                yield [i, *tail]
    else:
        yield []


class Acceptance(unittest.TestCase):
    def test_role_assignments(self):
        rows = catalog()
        self.assertEqual(len(rows), 186)
        self.assertEqual(
            {r["common_task"] for r in rows.values() if r["common_task"]},
            {"ad-profit", "product-test", "replenishment"},
        )
        self.assertFalse(
            any(
                row["production_approved"] or row["external_write"]
                for row in rows.values()
            )
        )
        self.assertEqual(set(RULES), set(OWNERS))
        for task in RULES:
            self.assertTrue(all(passages(task, DEFAULT).values()))

    def test_forward(self):
        case = forward()
        r = receipt(case)["result"]
        self.assertEqual(
            (r["book"], r["spot"], r["remeasurement_loss"], r["locked"], r["peak"]),
            (1000, 1077, 77, 583, 1021),
        )
        self.assertEqual([v["saving"] for v in r["scenarios"]], [73, -45])
        for changes in (
            {"covered_minor": 7001},
            {"maturity": "2026-09-29"},
            {"stress_rates": []},
            {"spot_rate": "NaN"},
            {"principal_minor": True},
            {"forward_rate": "0"},
        ):
            with self.assertRaises(ValueError):
                receipt(dict(case, payload=dict(case["payload"], **changes)))

    def test_clusters(self):
        case = clusters()
        r = receipt(case)["result"]
        self.assertAlmostEqual(r["difference"], 0.1)
        self.assertAlmostEqual(r["variance"], 0.025 / 31)
        narrow = receipt(dict(case, payload=dict(case["payload"], comparisons=1)))[
            "result"
        ]
        self.assertGreater(r["bonferroni95"][1], narrow["bonferroni95"][1])
        for key in ("independent", "randomized", "no_loss"):
            with self.assertRaises(ValueError):
                receipt(dict(case, payload=dict(case["payload"], **{key: False})))
        case["payload"]["arms"]["treated"][0]["id"] = "control1"
        with self.assertRaises(ValueError):
            receipt(case)

    def test_all_metric_leaves(self):
        cases = [x["case"] for x in build().values() if x["anchor"]] + [
            clusters(),
            forward(),
        ]
        n = 0
        for case in cases:
            record = receipt(case)
            result = record["result"]
            metrics = result.get("metrics", result)
            self.assertEqual(set(metrics), set(record["cross_checked"]))
            for path in leaves(metrics):
                copy = deepcopy(result)
                node = copy.get("metrics", copy)
                for step in path[:-1]:
                    node = node[step]
                v = node[path[-1]]
                node[path[-1]] = v + 1 if type(v) in (float, int) else "tampered"
                with (
                    self.subTest(case=case["id"], field=path),
                    self.assertRaises(ValueError),
                ):
                    verify(case["task"], case["payload"], copy)
                n += 1
            with self.assertRaises(ValueError):
                verify(case["task"], case["payload"], dict(metrics, unregistered=1))
        print("Mutated quantitative leaves:", n)

    def test_short_exclusion_preserves_hard_constraints(self):
        for question in [
            "看利润，不分析广告。",
            "只看毛利，本次不复核库存风险。",
            "核价；不讨论供应商。",
        ]:
            self.assertEqual(dispatch("unit", question, ["PPFC"])["owners"], ["PPFC"])
        for question in [
            "库存不够，能否接单？",
            "如果不分析库存，能继续吗？",
            "不分析库存会怎样？",
            "核算贡献，不讨论广告，但库存不足。",
        ]:
            self.assertIn("LIFD", dispatch("unit", question, ["PPFC"])["owners"])
        self.assertIn(
            "AAMO",
            dispatch("ad-profit", "广告后贡献，不分析广告。", ["AAMO", "PPFC"])[
                "owners"
            ],
        )

    def test_prepared_scope(self):
        from skill_runtime import registry

        names = registry()
        for spec in build().values():
            case = spec["case"]
            instructions = brief(case, spec["prompt"])
            self.assertEqual(
                {code for code, name in names.items() if name in instructions},
                set(spec["owners"]),
            )
            self.assertEqual(
                instructions,
                brief(dict(case, id="private", payload={}), spec["prompt"]),
            )
            self.assertNotIn(spec["prompt"], instructions)
            self.assertIn("仍须完成已明确范围内的资料读取与原表核算", instructions)
            self.assertIn("暂停受影响的业务决定", instructions)
        self.assertRaises(
            ValueError, brief, dict(case, synthetic=False), spec["prompt"]
        )
        self.assertRaises(ValueError, brief, case, "只翻译：库存不足")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "case.json").write_text(json.dumps(case))
            cmd = [
                sys.executable,
                ROOT / "scripts/session_intake.py",
                root,
                "--question",
                spec["prompt"],
            ]
            subprocess.run(cmd, check=True)
            path = root / "AGENTS.md"
            self.assertEqual(path.read_text(), instructions)
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(path.read_text(), instructions)

    def test_closed_session(self):
        spec = build()["Q02"]
        case = spec["case"]
        request = dict(
            case=case,
            question=spec["prompt"],
            scope="synthetic store",
            version="v1",
            limits=dict(
                cash_minor=[400, 500], units=[0, 0], admission=True, quality=True
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.json"
            target = Path(tmp) / "receipt.json"
            path.write_text(json.dumps(case))
            events = []
            for program, args in [
                (
                    "governance/load_materials.py",
                    [
                        "--entry",
                        "SKILL.md",
                        "--case",
                        path,
                        "--question",
                        spec["prompt"],
                    ],
                ),
                ("scripts/execute_case.py", [path, "--save", target]),
            ]:
                out = subprocess.check_output(
                    [sys.executable, "-B", ROOT / program, *args], text=True
                )
                events.append(
                    dict(
                        type="item.completed",
                        item=dict(
                            id=program,
                            type="command_execution",
                            command=" ".join(map(str, [program, *args])),
                            aggregated_output=out,
                            exit_code=0,
                        ),
                    )
                )
            saved = json.loads(target.read_text())

        def report(req=request, ev=events, stored=saved):
            return review_session(req, ev, stored)["evidence"]

        initial = report()
        self.assertEqual(initial["status"], "blocked")
        self.assertEqual(set(initial["slots"]), {"AAMO", "PPFC"})
        request["results"] = {
            owner: dict(
                slot,
                reviewer="synthetic " + owner,
                source_ref="synthetic ledger",
                counterevidence="return window may reopen",
                stop="pause on mismatch",
                constraint="cash limit",
                evidence="original orders",
                conclusion=owner + " review only",
                recovery="reconcile ledger",
                state="verified",
                conflict=False,
                metric="ad_contribution_profit",
                value=200.0,
                application="deduct spend once",
            )
            for owner, slot in initial["slots"].items()
        }
        accepted = report()
        self.assertEqual(accepted["status"], "review_required", accepted["issues"])
        self.assertFalse(accepted["owner_signatures_verified"])
        self.assertIn("saved_receipt", report(stored=None)["issues"])
        self.assertIn("recompute_after_read", report(ev=events[::-1])["issues"])
        self.assertIn("read_again_then_recalculate", report(ev=events[1:])["issues"])
        self.assertIn("event_identity", report(ev=events + events)["issues"])
        self.assertIn(
            "binding:PPFC",
            report(req=dict(request, question="同一数据的不同问题"))["issues"],
        )
        self.assertIn(
            "binding:AAMO",
            report(req=dict(request, limits=dict(request["limits"], units=[0, 1])))[
                "issues"
            ],
        )
        for change in [
            dict(reviewer="synthetic PPFC"),
            dict(conflict=True),
            dict(counterevidence=""),
            dict(stop=""),
            dict(value=201),
            dict(owner="PPFC"),
        ]:
            amended = deepcopy(request)
            amended["results"]["AAMO"].update(change)
            self.assertEqual(report(req=amended)["status"], "blocked")

    def test_recovery(self):
        with tempfile.TemporaryDirectory() as t:
            file = Path(t) / "case.json"
            for spec in build().values():
                case = spec["case"]
                file.write_text(json.dumps(case))
                route = dispatch(case["task"], spec["prompt"], OWNERS[case["task"]])

                def load(*args):
                    return subprocess.check_output(
                        [
                            sys.executable,
                            "-B",
                            ROOT / "governance/load_materials.py",
                            "--case",
                            file,
                            "--entry",
                            "SKILL.md",
                            "--question",
                            spec["prompt"],
                            *args,
                        ],
                        text=True,
                    )

                events = []

                def add(text):
                    events.append(
                        dict(
                            type="item.completed",
                            item=dict(
                                id=str(len(events)),
                                command="load_materials.py",
                                type="command_execution",
                                exit_code=0,
                                aggregated_output=text,
                            ),
                        )
                    )

                codes = route["materials"]
                add(load()[:100])
                self.assertTrue(coverage(events, codes, case)["missing"])
                for code in codes:
                    for layer in ("core", "deep"):
                        add(load("--layer", layer, "--only", code))
                seen = coverage(events, codes, case)
                self.assertFalse(seen["missing"])
                self.assertEqual(set(seen["specialized"]), set(codes))
                self.assertTrue(set(route["owners"]) <= set(seen["methods"]))


if __name__ == "__main__":
    unittest.main()
