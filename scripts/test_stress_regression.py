import copy
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledger_evidence import cost_book
from run_starter import ROOT, run
from reconcile_reports import FIELDS, reconcile
from portfolio_audit import portfolio


class Stress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name) / "run"
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/stress_regression.py"), str(cls.root)],
            cwd=ROOT,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        src = cls.root / "inputs/DE-B"
        cls.meta = json.loads((src / "meta.json").read_text())
        cls.raw = {k: (src / (k + ".csv")).read_bytes() for k in FIELDS}
        cls.ev = json.loads((src / "evidence.json").read_text())

    def test_original_28_and_portfolio(self):
        report = json.loads((self.root / "results/portfolio-result.json").read_text())
        self.assertEqual(
            report["market_usd_minor"], {"US": 1617383, "GB": -463919, "DE": 280072}
        )
        self.assertEqual(
            report["series_usd_minor"], {"A": 2629045, "B": 385950, "C": -1581459}
        )
        self.assertEqual(report["total_usd_minor"], 1433536)
        audit = reconcile(self.meta, self.raw, self.ev)["audit"]
        self.assertEqual(audit["late_refund_minor"], 80749)
        self.assertEqual(audit["overlapping_minor"], 1014867)

    def test_weighted_and_fifo(self):
        def receipt(key, amount):
            return dict(
                kind="receipt",
                date="2026-01-01",
                source_currency="USD",
                currency="USD",
                source_per_local=1,
                source_minor=amount,
                freight_minor=0,
                landed_minor=amount,
                lot=key,
                units=2,
                fx_ref="same",
            )

        def issue(key):
            return dict(kind="issue", date="2026-01-01", order_id=key, units=1)

        events = [receipt("1", 100), issue("A"), receipt("2", 200), issue("B")]
        fifo = cost_book(events, "USD", "fifo")
        avg = cost_book(events, "USD", "moving_average")
        self.assertEqual((fifo[0]["B"], avg[0]["B"]), (100, 167))
        self.assertEqual((fifo[2], avg[2]), (400, 333))
        events.extend([issue("C"), issue("D")])
        self.assertEqual(
            sum(cost_book(events, "USD", "moving_average")[0].values()), 600
        )

    def test_evidence_coverage(self):
        ev = copy.deepcopy(self.ev)
        ev["refunds_through"] = "2026-09-21"
        ev["refund_days"] = 60
        self.assertFalse(reconcile(self.meta, self.raw, ev)["mature"])
        with self.assertRaises(ValueError):
            reconcile(dict(self.meta, require_evidence=True), self.raw)
        for group, field, value in [
            ("movements", "source_per_local", 0),
            ("pools", "spend", 1),
            ("refunds", "posted", "2027-01-01"),
            ("claims", "minor", 0),
        ]:
            ev = copy.deepcopy(self.ev)
            ev[group][0][field] = value
            with self.assertRaises(ValueError):
                reconcile(self.meta, self.raw, ev)

    def test_imported_quote_and_pool(self):
        ev = copy.deepcopy(self.ev)
        next(iter(ev["fx_book"].values()))["expires"] = "2026-03-31"
        with self.assertRaisesRegex(ValueError, "validity"):
            reconcile(self.meta, self.raw, ev)
        ev = copy.deepcopy(self.ev)
        ev["pools"][0]["unallocated"] = 1
        with self.assertRaisesRegex(ValueError, "conserved"):
            reconcile(self.meta, self.raw, ev)

    def test_random_combinations(self):
        rng = random.Random(1030)
        for _ in range(50):
            ev = copy.deepcopy(self.ev)
            # Corrupt BOTH a campaign and an independent second ledger.
            group, field = rng.choice(
                [
                    ("claims", "minor"),
                    ("refunds", "minor"),
                    ("movements", "landed_minor"),
                ]
            )
            other = rng.choice([r for r in ev[group] if field in r])
            other[field] += rng.randint(1, 900)
            rng.choice(ev["pools"])["spend"] += rng.randint(1, 1000)
            with self.assertRaises(ValueError):
                reconcile(self.meta, self.raw, ev)

    def test_verified_inbound(self):
        payload = json.loads((self.root / "inputs/DE-B/replenishment.json").read_text())
        data = payload["data"]
        data["timeline"][18]["eligible_arrival"] = 0
        row = data["timeline"][0]
        row.update(
            eligible_arrival=250,
            receipt_verified=True,
            receipt_ref="PO-A",
            sellable_date=data["order_date"],
        )
        self.assertEqual(run("replenishment", payload)["status"], "inconclusive")
        row.update(receipt_type="existing_inbound")
        self.assertEqual(run("replenishment", payload)["signal"], "scenario_only")
        row["receipt_verified"] = False
        self.assertEqual(run("replenishment", payload)["signal"], "arrival_unverified")


if __name__ == "__main__":
    unittest.main()
