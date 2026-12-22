import unittest
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from prepare_session import prepare, digest, dispatch, OWNERS
from execution_benchmark import build


class Session(unittest.TestCase):
    def test_materials_only(self):
        data = prepare("协调复核", ["COPO"])
        self.assertEqual(set(data["record"]["materials"]), {"policy", "COPO"})
        self.assertFalse(data["record"]["model_read_verified"])
        self.assertEqual(digest(data["record"]), data["checksum"])

    def test_held_out_affirmative_vs_excluded_business_scope(self):
        expected = {"PPFC"}
        for affirmative, excluded, required in (
            (
                "核算商品贡献，并评估广告是否继续投放。",
                "广告已花费100，只核算商品贡献，不需要投放建议。",
                "AAMO",
            ),
            (
                "核算商品利润，但请评估库存风险。",
                "核算商品利润，但库存不在本次范围内。",
                "LIFD",
            ),
            (
                "Compute contribution margin and assess paid ads.",
                "Compute contribution margin, but do not assess paid ads.",
                "AAMO",
            ),
            (
                "Estimate contribution margin and assess safety stock.",
                "Estimate contribution margin; safety stock review is out of scope.",
                "LIFD",
            ),
            (
                "Compute contribution margin, shut down paid ads if needed.",
                "Compute contribution margin; don't review paid ads.",
                "AAMO",
            ),
        ):
            with self.subTest(affirmative=affirmative, excluded=excluded):
                positive = dispatch("unit", affirmative, OWNERS["unit"])
                negative = dispatch("unit", excluded, OWNERS["unit"])
                self.assertEqual(set(positive["owners"]), expected | {required, "COPO"})
                self.assertEqual(set(negative["owners"]), expected)
                self.assertNotIn(required, negative["signals"])

    def test_held_out_qualifications_remain_in_scope(self):
        route = dispatch(
            "unit", "只核算贡献，库存不足但广告先不暂停，能否继续供货？", OWNERS["unit"]
        )
        self.assertEqual(set(route["owners"]), {"PPFC", "LIFD", "AAMO", "COPO"})
        route = dispatch(
            "unit", "Estimate contribution margin without current inventory data.", OWNERS["unit"]
        )
        self.assertEqual(set(route["owners"]), {"PPFC", "LIFD", "COPO"})
        route = dispatch(
            "unit", "Compute contribution margin. If we don't assess inventory, can we proceed?",
            OWNERS["unit"],
        )
        self.assertEqual(set(route["owners"]), {"PPFC", "LIFD", "COPO"})
        route = dispatch(
            "unit", "Compute contribution margin and do not review inventory or paid ads.",
            OWNERS["unit"],
        )
        self.assertEqual(set(route["owners"]), {"PPFC"})
        route = dispatch(
            "ad-profit", "核算广告后贡献，不另行评估广告。", OWNERS["ad-profit"]
        )
        self.assertEqual(set(route["owners"]), {"PPFC", "AAMO", "COPO"})
        self.assertNotIn("AAMO", route["signals"])

    def test_held_out_copy_request_is_not_an_operating_case(self):
        for question in ("只翻译：库存充足，广告预算不变", "Translate only: the inventory is full."):
            with self.subTest(question=question):
                with self.assertRaisesRegex(ValueError, "copy-only"):
                    dispatch("unit", question, OWNERS["unit"])

    def test_delay(self):
        spec = build()["J07"]

        def run(delay, cash):
            return prepare(
                spec["prompt"], [], spec["case"], dict(delay=delay, cash_units=cash)
            )["record"]

        data = run(7, 60)
        self.assertEqual(set(data["route"]["owners"]), set(spec["owners"]))
        shock = data["stress"]
        self.assertEqual(
            (
                shock["earliest_sellable"],
                shock["known_through"],
                shock["days_beyond_window"],
            ),
            ("2026-09-25", "2026-09-20", 5),
        )
        self.assertEqual(
            [x["closing"] for x in shock["path_without_new_order"]], [10, -20]
        )
        self.assertEqual(shock["original_unfunded_units"], 40)
        self.assertEqual(shock["capped_original_units"], 60)
        self.assertIsNone(shock["new_protection_quantile"])
        self.assertEqual(run(7, 19)["stress"]["capped_original_units"], 0)
        self.assertEqual(run(7, 65)["stress"]["capped_original_units"], 60)
        self.assertRaises(ValueError, run, -1, 60)
        self.assertRaises(ValueError, run, 7, False)
        self.assertEqual(data["status"], "blocked")

    def test_original_delay_pauses_without_quantity(self):
        from prepare_session import replenishment_gate
        spec = build()["J07"]
        got = replenishment_gate(spec["prompt"], spec["case"], {"delay": 7, "cash_units": 60})
        self.assertEqual(got["status"], "blocked")
        self.assertEqual(got["issues"], ["revised_schedule_missing", "demand_horizon"])
        self.assertIsNone(got["proposed_review_units"])
        self.assertEqual(got["bounds"]["days_beyond_window"], 5)

    def test_required_gate_resume_and_fail_closed_via_cli(self):
        from professional_review import ROOT
        spec = build()["J07"]
        base = copy.deepcopy(spec["case"])
        d = base["payload"]["data"]
        # Held-out opening stock and next week's demand, not a corrected J07 score.
        d.update(opening_available=90, current_inventory_position=90, target_inventory_position=190)
        revised = copy.deepcopy(base)
        revised["id"] = "J07-held-out-revised"
        data = revised["payload"]["data"]
        data["cash_capacity_units"] = 60
        data["production_days"] += 7
        data["timeline"][1]["eligible_arrival"] = 0
        data["timeline"].append(dict(
            period="week-3", demand=20, eligible_arrival=60, reservation=0, expected_loss=0,
            protection_floor=0, receipt_type="planned_order", receipt_ref="new-1",
            receipt_verified=True, sellable_date="2026-09-25",
        ))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base_file = root / "base.json"
            changed_file = root / "revised.json"
            base_file.write_text(json.dumps(base))
            changed_file.write_text(json.dumps(revised))

            def trace(tag, script, args):
                raw = subprocess.check_output([sys.executable, "-B", ROOT / script, *args], text=True)
                return dict(type="item.completed", item=dict(
                    type="command_execution", id=tag, command=script, exit_code=0, aggregated_output=raw,
                ))

            events = [
                trace("read", "governance/load_materials.py", ["--case", base_file, "--question", spec["prompt"], "--entry", "SKILL.md"]),
                trace("base", "scripts/execute_case.py", [base_file]),
                trace("rev", "scripts/execute_case.py", [changed_file]),
            ]
            request = dict(question=spec["prompt"], case=base, revised_case=revised,
                           shock={"delay": 7, "cash_units": 60}, events=events)
            req = root / "request.json"

            def run(label, **changes):
                req.write_text(json.dumps(dict(request, **changes)))
                output = root / (label + ".json")
                call = subprocess.run([sys.executable, "-B", ROOT / "scripts/prepare_session.py",
                                       req, output, "--replenishment-gate"], text=True, capture_output=True)
                self.assertEqual(call.returncode, 0, call.stderr)
                result = json.loads(output.read_text())
                self.assertEqual(result, json.loads(call.stdout))
                self.assertEqual(result["checksum"], digest(result["record"]))
                return result["record"]

            pending = run("pending")
            self.assertEqual(pending["issues"], ["owner_receipts"])
            self.assertIsNone(pending["proposed_review_units"])
            rows = {code: dict(slot, reason="verified scoped synthetic evidence", conflict=False)
                    for code, slot in pending["review_slots"].items()}
            ready = run("ready", results=rows)
            self.assertEqual(ready["status"], "review_required")
            self.assertEqual(ready["proposed_review_units"], 60)
            self.assertFalse(ready["external_write"])
            self.assertFalse(ready["production_ready"])
            self.assertFalse(ready["independent_signoff"])
            self.assertEqual(json.loads((root / "pending.json").read_text())["record"], pending)
            self.assertIn("materials", run("no-read", events=events[1:], results=rows)["issues"])
            self.assertIn("calculation_order", run("wrong-order", events=[events[0], events[2], events[1]], results=rows)["issues"])
            bad = dict(rows, PPFC=dict(rows["PPFC"], version="old"))
            self.assertIn("owner_receipt:PPFC", run("wrong-version", results=bad)["issues"])
            no_supplier = {k: v for k, v in rows.items() if k != "SPPQ"}
            self.assertIn("owner_receipts", run("no-supplier", results=no_supplier)["issues"])

            # Closing is positive after the receipt, but the floor broke before arrival.
            bad_case = copy.deepcopy(revised)
            bad_case["payload"]["data"]["timeline"][2]["demand"] = 40
            bad_run = run("late-gap", revised_case=bad_case, results=rows)
            self.assertEqual(bad_run["status"], "blocked")
            self.assertIn("intraperiod_floor:week-3", bad_run["issues"])
            for tag, edits in [
                ("outside-week", {"sellable_date": "2026-09-28"}),
                ("ahead-of-eta", {"sellable_date": "2026-09-22"}),
                ("above-cash-cap", {"eligible_arrival": 70}),
            ]:
                invalid = copy.deepcopy(revised)
                invalid["payload"]["data"]["timeline"][2].update(edits)
                stopped = run(tag, revised_case=invalid)
                self.assertEqual(stopped["status"], "blocked")
                self.assertIn("revised_input_invalid", stopped["issues"])
                self.assertIsNone(stopped["proposed_review_units"])
            fewer = copy.deepcopy(revised)
            fewer["payload"]["data"]["timeline"][2]["eligible_arrival"] = 40
            self.assertIn("unmatched_revised_quantity", run("partial-arrival", revised_case=fewer)["issues"])
            moved = copy.deepcopy(revised)
            moved["payload"]["data"]["timeline"][2]["receipt_type"] = "existing_inbound"
            self.assertIn("unbound_existing_inbound:week-3", run("masquerade", revised_case=moved)["issues"])

    def test_refund_gate_single_owner_and_adjacent_intent_via_cli(self):
        from professional_review import ROOT
        spec = build()["Q05"]
        case = copy.deepcopy(spec["case"])
        # Hold out different amounts and a third refund month from the old panel.
        case["id"] = "refund-holdout"
        case["payload"]["cutoff"] = "2026-04-30"
        case["payload"]["events"].append(
            dict(id="holdout", date="20260401", order="A", amount_minor=400)
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, request = root / "case.json", root / "request.json"
            source.write_text(json.dumps(case))
            question = spec["prompt"]
            events = []
            for name, cmd, args in [
                ("materials", "governance/load_materials.py",
                 ["--case", source, "--question", question, "--entry", "SKILL.md"]),
                ("receipt", "scripts/execute_case.py", [source]),
            ]:
                output = subprocess.check_output([sys.executable, "-B", ROOT / cmd, *args], text=True)
                events.append(dict(type="item.completed", item=dict(
                    type="command_execution", id=name, aggregated_output=output, command=cmd, exit_code=0,
                )))

            def run(label, q=question, trace=events):
                request.write_text(json.dumps(dict(question=q, case=case, events=trace)))
                out = root / (label + ".json")
                reply = json.loads(subprocess.check_output(
                    [sys.executable, "-B", ROOT / "scripts/prepare_session.py", request, out, "--refund-gate"],
                    text=True,
                ))
                self.assertEqual(reply, json.loads(out.read_text()))
                self.assertEqual(digest(reply["record"]), reply["checksum"])
                return reply["record"]

            result = run("pass")
            self.assertEqual(result["status"], "review_required")
            self.assertEqual(result["route"]["owners"], ["PPFC"])
            self.assertEqual(result["receipt"]["result"]["cohort_net_minor"], 4600)
            self.assertEqual(result["receipt"]["result"]["cash_refunds_minor"]["2026-04"], 400)
            self.assertFalse(result["external_write"])
            self.assertFalse(result["independent_signoff"])
            wrong = run("additional-owner", q=question + "；并基于库存安全线评估补货。")
            self.assertEqual(set(wrong["route"]["owners"]), {"PPFC", "LIFD", "COPO"})
            self.assertEqual(wrong["issues"], ["additional_owner_review_required"])
            self.assertIsNone(wrong["receipt"])
            cut = copy.deepcopy(events)
            cut[0]["item"]["aggregated_output"] = cut[0]["item"]["aggregated_output"][:500]
            self.assertIn("materials", run("truncated", trace=cut)["issues"])
            self.assertIn("calculation_order", run("reverse", trace=list(reversed(events)))["issues"])
            late = copy.deepcopy(events[0])
            late["item"]["id"] = "second-complete-read"
            repeated = run("repeat-after-calculation", trace=[*events, late])
            self.assertEqual(repeated["status"], "review_required")
            self.assertEqual(repeated["material_evidence"]["full"]["PPFC"]["event"], "materials")


    def test_coordination_cli_blocks_truncated_read_and_requires_upstream_proof(self):
        from professional_review import ROOT, chapter, packet
        from route_benchmark import CASES
        self.assertEqual(CASES[13][0], "COPO")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            request = root / "coordination.json"
            full = "\n\n".join([chapter("COPO"), *packet(["COPO"]).values()])
            item = dict(type="command_execution", id="coordinator-read", exit_code=0,
                        command="read COPO references", aggregated_output=full)

            def run(label, output):
                event = dict(type="item.completed", item=dict(item, aggregated_output=output))
                request.write_text(json.dumps(dict(events=[event])))
                target = root / (label + ".json")
                observed = subprocess.check_output(
                    [sys.executable, "-B", ROOT / "scripts/prepare_session.py", request,
                     target, "--coordination-review"], text=True,
                )
                self.assertEqual(json.loads(observed), json.loads(target.read_text()))
                return json.loads(observed)["record"]

            cut = run("cut", full[:500])
            self.assertFalse(cut["material_observed"])
            self.assertIn("copo_material_or_workflow_incomplete", cut["issues"])
            complete = run("complete", full)
            self.assertEqual(complete["issues"], ["upstream_proof_missing"])
            self.assertTrue(complete["material_observed"])
            self.assertFalse(complete["model_read_verified"])
            self.assertFalse(complete["production_ready"])
            self.assertEqual(complete["status"], "blocked")

            request.write_text(json.dumps(dict(events=[], now="2000-01-01T00:00:00Z")))
            target = root / "backdated.json"
            command = subprocess.run(
                [sys.executable, "-B", ROOT / "scripts/prepare_session.py", request,
                 target, "--coordination-review"], capture_output=True, text=True,
            )
            self.assertNotEqual(command.returncode, 0)
            self.assertFalse(target.exists())

    def test_single_owner(self):
        spec = build()["Q05"]
        self.assertEqual(
            prepare(spec["prompt"], [], spec["case"])["record"]["route"]["owners"],
            ["PPFC"],
        )


if __name__ == "__main__":
    unittest.main()
