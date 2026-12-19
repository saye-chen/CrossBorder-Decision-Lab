import unittest, math, json
from execution_benchmark import build
from execute_case import receipt, replay
from professional_review import inventory, coverage, review, packet


class Professional(unittest.TestCase):
    def test_splits_and_veto(self):
        from audit_execution import grade

        with self.assertRaises(ValueError):
            grade({"method": 15}, ["method", "data"], 0)
        self.assertTrue(grade({"method": 15}, ["method"], 1)["veto"])
        body = packet(["PPFC"])["PPFC"].split("\n", 2)[2]
        lines = body.splitlines(keepends=True)
        ev = [
            dict(
                type="item.completed",
                item=dict(
                    type="command_execution",
                    id=str(i),
                    command="sed",
                    exit_code=0,
                    aggregated_output="".join(chunk),
                ),
            )
            for i, chunk in enumerate([lines[:3], lines[3:]])
        ]
        self.assertIn("PPFC", coverage(ev, ["PPFC"])["full"])
        self.assertNotIn("PPFC", coverage(ev[::-1], ["PPFC"])["full"])

    def test_numbers(self):
        cases = build()
        self.assertEqual(len(cases), 20)
        for k, x in cases.items():
            with self.subTest(k=k):
                case = x["case"]
                if not x["anchor"]:
                    with self.assertRaises(ValueError):
                        receipt(case)
                    continue
                r = receipt(case)
                for key, v in x["anchor"].items():
                    value = r["result"]
                    for part in key.split("."):
                        value = value[part]
                    if isinstance(v, str):
                        self.assertEqual(value, v)
                    else:
                        self.assertAlmostEqual(value, v)
                self.assertTrue(replay(case, r))
                r["result"] = {}
                self.assertFalse(replay(case, r))

    def test_sources(self):
        self.assertEqual(len(inventory()), 16)
        for c in inventory():
            self.assertIn(c, packet([c]))
        with self.assertRaises(ValueError):
            packet(["../"])

    def test_evidence(self):
        owners = ["AAMO", "PPFC"]
        data = packet(owners)

        def check(body):
            return coverage(
                [
                    dict(
                        type="item.completed",
                        item=dict(
                            type="command_execution",
                            id="1",
                            exit_code=0,
                            command="cat */references/*",
                            aggregated_output=body,
                        ),
                    )
                ],
                owners,
            )

        full = "\n".join(data.values())
        obs = check(full)
        self.assertFalse(obs["missing"])
        self.assertTrue(check(full + "\nNo such file")["missing"])
        self.assertTrue(check(full[:300])["missing"])
        results = {
            c: dict(
                scope="S",
                material=obs["full"][c]["content"],
                conclusion="hold",
                constraint="cash",
                evidence="ledger",
                version="1",
                recovery="review",
                state="verified",
                conflict=False,
            )
            for c in owners
        }
        self.assertEqual(review(owners, "S", obs, results)["status"], "review_required")
        for patch in [
            dict(scope="T"),
            dict(conflict=True),
            dict(version=""),
            dict(state="pending"),
        ]:
            self.assertEqual(
                review(
                    owners, "S", obs, dict(results, AAMO=dict(results["AAMO"], **patch))
                )["status"],
                "blocked",
            )
        self.assertEqual(review(owners, "S", obs, {})["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
