"""Offline checks for installed execution and measured routing. Never invoke a live model in CI."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import audit_codex_panel as audit
import install_skills
import skill_runtime as runtime
from run_starter import ROOT, TASKS, run


class SkillRuntime(unittest.TestCase):
    def test_all_installed_dependencies_and_physical_cd(self):
        with tempfile.TemporaryDirectory(prefix="skills check ") as tmp:
            dest = Path(tmp) / "skills"
            names = list(runtime.registry().values())
            self.assertEqual(len(set(names)), 16)
            self.assertEqual(install_skills.install(dest, names), [])
            self.assertFalse((dest / runtime.GOV).exists())
            for name in names:
                entry = dest / name
                with self.subTest(name=name):
                    files = runtime.dependencies(entry)
                    self.assertIn(runtime.GOV, files)
                    self.assertIn(name + "/agents/openai.yaml", files)
                    text = (entry / "SKILL.md").read_text()
                    self.assertIn("cd -P 'DIR'", "\n".join(text.splitlines()[:15]))
                    command = text.split("```sh\n", 1)[1].split("\n", 1)[0]
                    # Exercise the documented form without evaluating Markdown as shell.
                    ref = command.split("head -25 ")[1]
                    self.assertIn(name + "/" + ref, files)
                    out = subprocess.check_output(
                        [
                            "sh",
                            "-c",
                            'cd -P "$1" && cat ../governance/interaction/interaction-governance.md && head -25 "$2"',
                            "sh",
                            str(entry),
                            ref,
                        ],
                        text=True,
                    )
                    self.assertTrue(out.startswith((ROOT / runtime.GOV).read_text()))
                    self.assertIn((entry / ref).read_text().splitlines()[0], out)

    def test_wrong_checkout_and_dangling_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            name = runtime.registry()["AAMO"]
            for target in ("missing", runtime.registry()["PPFC"]):
                link = dest / name
                link.symlink_to(ROOT / target)
                self.assertTrue(install_skills.install(dest, [name], True))
                self.assertEqual(link.readlink(), ROOT / target)
                link.unlink()

    def test_declared_decisions_and_material_evidence(self):
        self.assertEqual(
            runtime.required_entries(["advertising", "inventory"]),
            {"AAMO", "LIFD", "COPO"},
        )
        self.assertEqual(
            runtime.required_entries(["advertising", "pricing_profit"]),
            {"AAMO", "PPFC", "COPO"},
        )
        self.assertEqual(
            runtime.task_entries(["AAMO"], {"ad-profit": {}}), {"AAMO", "PPFC", "COPO"}
        )
        name = runtime.registry()["AAMO"]
        ref = "references/professional-depth-governance.md"
        gov = (ROOT / runtime.GOV).read_text()
        material = (ROOT / name / ref).read_text()
        item = dict(
            type="command_execution",
            command=f"cat SKILL.md {runtime.GOV} {ref}",
            aggregated_output=f"name: {name}\n" + gov + material,
            exit_code=0,
            id="item",
        )

        def read(i):
            return runtime.evidence([dict(type="item.completed", item=i)], ["AAMO"])

        good = read(item)
        self.assertTrue(good["governance_read"])
        self.assertEqual(good["materials"], ["AAMO"])
        self.assertFalse(read(dict(item, exit_code=1))["governance_read"])
        self.assertFalse(read(dict(item, aggregated_output=gov))["materials"])

    def test_joint_requirements(self):
        for constraint in ("LIFD", "PPFC"):
            owners = ["AAMO", constraint]
            needed = runtime.required_entries(owners)
            self.assertEqual(needed, {"AAMO", constraint, "COPO"})
            for missing in needed:
                seen = dict(
                    activated=sorted(needed - {missing}),
                    materials=sorted(needed),
                    governance_read=True,
                )
                self.assertIn(
                    "activated_missing:" + missing,
                    runtime.check_execution(owners, seen, calculations={}, receipts={})[
                        "errors"
                    ],
                )
        self.assertEqual(runtime.required_entries(["AAMO", "ECAE"]), {"AAMO", "ECAE"})
        self.assertEqual(runtime.required_entries(["COPO"]), {"COPO"})
        for bad in ([], ["unknown"], ["AAMO", "AAMO"]):
            with self.assertRaises(ValueError):
                runtime.required_entries(bad)

    def test_recompute_and_reject_tampering(self):
        for task, (_, owners) in TASKS.items():
            with self.subTest(task=task):
                data = audit.load(ROOT / f"examples/starter/{task}.json")
                receipt = run(task, data)
                reads = list(runtime.required_entries(owners))
                obs = dict(governance_read=True, activated=reads, materials=reads)

                def check(receipts, evidence=obs):
                    return runtime.check_execution(
                        owners, evidence, calculations={task: data}, receipts=receipts
                    )

                good = check({task: receipt})
                self.assertEqual(good["status"], "evidence_consistent")
                self.assertFalse(good["external_write"])
                self.assertEqual(check({})["status"], "blocked")
                for change in (dict(governance_read=False), dict(materials=[])):
                    self.assertEqual(
                        check({task: receipt}, dict(obs, **change))["status"], "blocked"
                    )
                for field in (
                    "input_hash",
                    "calculation_hash",
                    "model_hash",
                    "metrics",
                    "status",
                ):
                    bad = dict(receipt, **{field: "tampered"})
                    self.assertEqual(check({task: bad})["status"], "blocked")


class TraceAudit(unittest.TestCase):
    def test_only_observed_read_counts(self):
        item = dict(
            type="command_execution",
            id="a",
            command="cat SKILL.md",
            aggregated_output="---\nname: sample\n---",
            exit_code=0,
        )
        event = dict(type="item.completed", item=item)

        def inspect(events):
            return audit.observe(events, {"X": {"skill": "sample"}})

        self.assertEqual(inspect([event])["activated"], ["X"])
        self.assertFalse(
            inspect(
                [
                    dict(event, type="item.started"),
                    dict(event, item=dict(item, type="agent_message")),
                    dict(event, item=dict(item, aggregated_output="No such file")),
                ]
            )["activated"]
        )
        miss = dict(
            event,
            item=dict(
                item,
                id="b",
                command="cat interaction-governance.md",
                exit_code=1,
                aggregated_output="interaction-governance.md: No such file",
            ),
        )
        ok = dict(
            event,
            item=dict(
                item,
                id="c",
                command="cat interaction-governance.md",
                aggregated_output="# Interaction Governance\n",
            ),
        )
        self.assertEqual(inspect([miss, ok])["path_errors"], ["b"])
        self.assertEqual(inspect([miss, ok])["governance_items"], ["c"])

        grouped = dict(ok, item=dict(
            ok["item"], command="head -6 {interaction-governance,operator-delivery}.md"
        ))
        self.assertEqual(inspect([grouped])["governance_items"], ["c"])

    def test_blind_review_binding(self):
        row = dict(case="Q", arm="none", answer_sha256="sha")
        key = {"Q": ["candidate", "none", "base"]}
        record = dict(
            id="Q-B",
            hash="sha",
            reason="No evidence",
            critical_errors=1,
            task_pass=False,
        )

        def bind(*records):
            return audit.blind_judgments(
                [row], key, dict(reviewer="expert", records=records)
            )

        self.assertFalse(bind(record)[0]["task_pass"])
        for change in [
            dict(hash="other"),
            dict(task_pass=True),
            dict(reason=" "),
            dict(id="Q-A"),
        ]:
            with self.assertRaises(ValueError):
                bind(dict(record, **change))
        with self.assertRaises(ValueError):
            bind(record, record)

    def test_trace_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            plan = dict(
                benchmark_hash="test",
                profiles=dict(none={}, candidate={}),
                cases=dict(Q=dict(owners=[])),
            )
            usage = dict(input_tokens=7, cached_input_tokens=5, output_tokens=2)
            stats = dict(
                arm="none",
                case="Q",
                benchmark_hash="test",
                trace_ref="t",
                catalog=[],
                elapsed_ms=15,
                tokens=9,
                usage=usage,
                answer_sha256=hashlib.sha256(b"answer").hexdigest(),
                **dict.fromkeys(audit.ENV, "fixture"),
            )
            events = [
                dict(type="thread.started", thread_id="t"),
                dict(type="turn.started"),
                dict(
                    type="item.completed",
                    item=dict(phase="final_answer", text="answer"),
                ),
                dict(type="turn.completed", usage=usage),
            ]
            (folder / "events.jsonl").write_text("\n".join(map(json.dumps, events)))
            (folder / "answer.md").write_text("answer")

            def read(record):
                (folder / "stats.json").write_text(json.dumps(record))
                return audit.trace(folder, plan, "none", "Q")

            self.assertEqual(read(stats)["cached"], 5)
            for key, bad in dict(
                tokens=8, elapsed_ms=0, catalog=["X"], trace_ref="reuse", case="wrong"
            ).items():
                with self.assertRaises(ValueError):
                    read(dict(stats, **{key: bad}))
            (folder / "answer.md").write_text("other")
            with self.assertRaises(ValueError):
                read(stats)


if __name__ == "__main__":
    unittest.main()
