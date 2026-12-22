import unittest, tempfile, json, subprocess, sys
from pathlib import Path
from unittest.mock import patch
from professional_review import (
    ROOT,
    dispatch,
    chapter,
    coverage,
    handoff,
    digest,
    packet,
    OWNERS,
    receipt,
    inventory,
)
from execution_benchmark import build
from second_pass import verify
from assurance import accounts, historical, score_panel
import load_materials


class Followup(unittest.TestCase):
    def test_assets_and_recovery(self):
        for code, row in inventory().items():
            self.assertTrue(row["workflow"]["content"])
            self.assertEqual(
                len(row["assets"]), len(set(row["documents"] + row["scripts"]))
            )
        with patch.object(
            load_materials, "read_source", side_effect=[OSError(), OSError(), "ok"]
        ) as reader:
            self.assertEqual(load_materials.source("test"), "ok")
            self.assertEqual(reader.call_count, 3)
        with patch.object(
            load_materials, "read_source", side_effect=OSError()
        ) as reader:
            self.assertRaises(OSError, load_materials.source, "test")
            self.assertEqual(reader.call_count, 3)

    def test_routes(self):
        for cid, spec in build().items():
            task = spec["case"]["task"]
            route = dispatch(task, spec["prompt"], OWNERS[task])
            self.assertEqual(set(route["owners"]), set(spec["owners"]), cid)
            self.assertTrue(set(OWNERS[task]) <= set(route["materials"]))
        self.assertEqual(
            set(dispatch("unit", "工厂延期影响库存与现金", ["PPFC"])["owners"]),
            {"COPO", "LIFD", "SPPQ", "PPFC"},
        )

    def test_fx(self):
        row = dict(id="p", date="2026-02-15", amount_minor=700, rate="7")
        d = dict(
            currency="CNY",
            booked="2026-01-01",
            cutoff="2026-03-31",
            invoice_minor=2100,
            booking_rate="7",
            payments=[row, dict(row, id="b", date="2026-03-01", rate="5")],
        )
        case = dict(task="fx-settlement", payload=d, synthetic=True, id="x")
        result = receipt(case)["result"]
        self.assertEqual(
            result,
            dict(
                book_minor=300,
                open_source_minor=700,
                open_book_minor=100,
                fx_loss_minor=40,
                cash_by_month={"2026-02": 100, "2026-03": 140},
            ),
        )
        # Equivalent ISO date forms must reconcile into the same cash month.
        compact = dict(d, payments=[dict(row, date="20260215"), d["payments"][1]])
        self.assertEqual(receipt(dict(case, payload=compact))["result"], result)
        # A matching aggregate must not excuse bad timing or offsetting errors.
        for changes in [
            dict(cash_by_month={"2026-02": 140, "2026-03": 100}),
            dict(open_book_minor=101, fx_loss_minor=41),
        ]:
            self.assertRaises(
                ValueError, verify, "fx-settlement", d, dict(result, **changes)
            )
        self.assertEqual(set(verify("fx-settlement", d, result)), set(result))
        for change in [
            dict(rate=0),
            dict(id="p"),
            dict(date="2026-04-01"),
            dict(amount_minor=2000),
        ]:
            d["payments"][1] = dict(row, **{"id": "b", **change})
            self.assertRaises(ValueError, receipt, case)

    def test_recompute(self):
        for spec in build().values():
            if not spec["anchor"]:
                continue
            case = spec["case"]
            rec = receipt(case)
            result = rec["result"]
            result.get("metrics", result)[rec["cross_checked"][0]] = 999999
            self.assertRaises(ValueError, verify, case["task"], case["payload"], result)

    def test_ad_receipt_cannot_relabel_an_immature_period(self):
        case = build()["Q02"]["case"]
        data = case["payload"]["data"]
        rows = data if isinstance(data, list) else data["orders"]
        rows[0]["maturity"] = "immature"
        computed = receipt(case)["result"]
        metrics = computed["metrics"]
        self.assertEqual(metrics["status"], "provisional")
        for edits in [
            dict(status="mature"),
            dict(ad_spend=metrics["ad_spend"] + 1),
            dict(pre_ad_contribution_profit=metrics["pre_ad_contribution_profit"] + 1),
        ]:
            tampered = dict(computed, metrics=dict(metrics, **edits))
            self.assertRaises(ValueError, verify, "ad-profit", case["payload"], tampered)

    def test_ad_receipt_preserves_supported_decimal_precision(self):
        case = build()["Q02"]["case"]
        row = case["payload"]["data"][0]
        for field in (
            "discount refund chargeback tax cogs fulfillment platform_fee service_cost ad_spend".split()
        ):
            row[field] = 0
        row.update(gross_revenue=0.110001, discount=0.11)
        case["payload"]["data"] = [row]
        self.assertEqual(receipt(case)["result"]["metrics"]["ad_contribution_profit"], 0.000001)
        row["gross_revenue"] = 0.1100005
        self.assertRaises(ValueError, receipt, case)

    def test_handoff(self):
        spec = build()["Q02"]
        case = spec["case"]
        codes = spec["owners"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.json"
            path.write_text(json.dumps(case))
            events = []
            for script, args in [
                (
                    "scripts/execute_case.py",
                    [str(path), "--save", str(path.with_suffix(".proof"))],
                ),
                (
                    "governance/load_materials.py",
                    [
                        "--case",
                        str(path),
                        "--question",
                        spec["prompt"],
                        "--entry",
                        "SKILL.md",
                    ],
                ),
            ]:
                output = subprocess.check_output(
                    [sys.executable, "-B", ROOT / script, *args], text=True
                )
                events.append(
                    dict(
                        type="item.completed",
                        item=dict(
                            type="command_execution",
                            command=script,
                            exit_code=0,
                            id=script,
                            aggregated_output=output,
                        ),
                    )
                )
            events.reverse()  # full materials before calculation
            observed = coverage(events, codes, case)
            rows = {
                k: dict(
                    scope="S",
                    version="v1",
                    material=observed["full"][k]["content"],
                    method_hash=observed["methods"][k]["content"],
                    application="deduct spend once",
                    metric="ad_contribution_profit",
                    value=200.0,
                    input_hash=digest(case),
                    conclusion="review",
                    constraint="cash",
                    recovery="evidence",
                    evidence="ledger",
                    state="verified",
                    conflict=False,
                )
                for k in codes
                if k != "COPO"
            }
            limits = dict(
                cash_minor=[100, 200], units=[0, 0], admission=True, quality=True
            )

            def run(i):
                return handoff(
                    case,
                    spec["prompt"],
                    "S",
                    "v1",
                    events,
                    rows,
                    limits,
                    Path(tmp) / str(i),
                )["status"]

            self.assertEqual(run(0), "review_required")
            self.assertRaises(FileExistsError, run, 0)
            limits["cash_minor"] = [201, 200]
            self.assertEqual(run(1), "blocked")
            limits["cash_minor"] = [1, 200]
            for i, change in enumerate(
                [
                    dict(version="v0"),
                    dict(value=210),
                    dict(conflict=True),
                    dict(method_hash=""),
                    dict(input_hash="old"),
                ],
                2,
            ):
                old = rows["AAMO"]
                rows["AAMO"] = dict(old, **change)
                self.assertEqual(run(i), "blocked")
                rows["AAMO"] = old
            events.reverse()
            self.assertEqual(run(10), "blocked")
            events.pop()
            self.assertEqual(run(9), "blocked")

    def test_handoff_separates_source_material_from_decision_authority(self):
        from prepare_session import prepare

        spec = build()["J06"]
        case, question = spec["case"], spec["prompt"]
        bundle = prepare(question, [], case)["record"]
        route = bundle["route"]
        context_only = "SPPQ"
        self.assertIn(context_only, route["tools"])
        self.assertIn(context_only, bundle["materials"])
        self.assertNotIn(context_only, route["owners"])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "case.json"
            source.write_text(json.dumps(case))
            commands = [
                ("scripts/execute_case.py", [str(source)]),
                ("governance/load_materials.py",
                 ["--case", str(source), "--question", question, "--entry", "SKILL.md"]),
            ]
            events = [
                dict(type="item.completed", item=dict(
                    type="command_execution", command=script, exit_code=0, id=script,
                    aggregated_output=subprocess.check_output(
                        [sys.executable, "-B", ROOT / script, *args], text=True
                    ),
                ))
                for script, args in commands
            ]
            events.reverse()
            observed = coverage(events, route["materials"], case)
            result = receipt(case)["result"]
            rows = {
                code: dict(
                    scope="S", version="v1", material=observed["full"][code]["content"],
                    method_hash=observed["methods"][code]["content"],
                    application="Use the lot value as an input to this domain's review.",
                    metric="remaining_minor", value=result["remaining_minor"],
                    input_hash=digest(case), conclusion="pending human review",
                    constraint="Japan scope", recovery="confirm documents",
                    evidence="cost replay", state="verified", conflict=False,
                )
                for code in route["owners"] if code != "COPO"
            }
            limits = dict(cash_minor=[100, 200], units=[0, 0], admission=True, quality=True)

            def run(i, trace=events, conclusions=rows):
                return handoff(case, question, "S", "v1", trace, conclusions, limits, root / str(i))

            self.assertEqual(run(0)["status"], "review_required")
            self.assertNotIn(context_only, bundle["assignments"])
            extra = dict(rows, SPPQ=rows["PPFC"])
            self.assertIn("scope", run(1, conclusions=extra)["issues"])
            missing_material = packet(route["materials"])[context_only].split("\n", 2)[2]
            shortened = dict(events[0]["item"])
            self.assertIn(missing_material, shortened["aggregated_output"])
            shortened["aggregated_output"] = shortened["aggregated_output"].replace(missing_material, "")
            trace = [dict(events[0], item=shortened), events[1]]
            self.assertIn("materials", run(2, trace=trace)["issues"])
            missing_owner = {k: v for k, v in rows.items() if k != "LTMA"}
            self.assertIn("scope", run(3, conclusions=missing_owner)["issues"])

    def test_receipt_publish_never_leaves_a_partial_final_file(self):
        from execute_case import save

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "receipt.json"
            with patch("os.fsync", side_effect=OSError("simulated disk failure")):
                with self.assertRaisesRegex(OSError, "simulated disk failure"):
                    save(path, {"state": "original"})
                self.assertEqual(list(root.iterdir()), [])
            save(path, {"state": "original"})
            self.assertEqual(json.loads(path.read_text()), {"state": "original"})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertRaises(FileExistsError, save, path, {"state": "override"})
            self.assertEqual(json.loads(path.read_text()), {"state": "original"})
            self.assertEqual(list(root.iterdir()), [path])
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                save(ROOT / "not-created.json", {"state": "original"})

    def test_external(self):
        self.assertRaises(
            ValueError,
            accounts,
            {"source_class": "synthetic_fixture"},
            {},
            None,
            "author",
            {},
        )
        self.assertRaises(
            ValueError,
            historical,
            {"prediction": {"source_class": "synthetic_fixture"}},
            {},
            None,
            {},
        )
        rubric = {"x": ["intent"]}
        rows = [
            dict(case="x", arm=a, answer_sha256=a)
            for a in ("none", "base", "candidate")
        ]
        key = {"x": [r["arm"] for r in rows]}
        review = dict(
            reviewer="external",
            conflict_of_interest="none",
            records=[
                dict(
                    id="x-" + l,
                    hash=r["arm"],
                    task_pass=False,
                    critical_errors=1,
                    reason="error",
                    scores=dict(intent=10),
                )
                for l, r in zip("ABC", rows)
            ],
        )

        def check():
            return score_panel(rows, key, review, rubric, digest(rubric), ["author"])

        self.assertTrue(check()["scores"]["x-A"]["veto"])
        review["reviewer"] = " Author "
        self.assertRaises(ValueError, check)


if __name__ == "__main__":
    unittest.main()
