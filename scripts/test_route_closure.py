import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from close_session import close
from native_tools import calculate, contracts, has_block, verify
from session_intake import GENERAL, install


class Tests(unittest.TestCase):
    def test_no_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            install(tmp, "private")
            self.assertEqual((Path(tmp) / "AGENTS.md").read_text(), GENERAL)
            self.assertNotIn("private", GENERAL)
            self.assertRaises(FileExistsError, install, tmp, "overwrite")

    def test_registry(self):
        rows = contracts()
        self.assertEqual(len(rows), 169)
        self.assertEqual(len({v["source"] for v in rows.values()}), 130)
        self.assertTrue(has_block({"rows": [{"valid": False}]}))

    def test_replay(self):
        request = {
            "id": "test",
            "synthetic": True,
            "tool": "PPFC.evaluate_business_model_scenario.spreadsheet_value",
            "arguments": {"value": "2.55"},
        }
        value = calculate(request)
        self.assertEqual(value["result"], "2.55")
        stored = {"request": request, "receipt": deepcopy(value)}
        verify(request, calculate(request), stored)
        stored["receipt"]["result"] = "2.56"
        self.assertRaises(ValueError, verify, request, value, stored)
        self.assertRaises(KeyError, calculate, dict(request, tool="os.system"))
        self.assertRaises(ValueError, calculate, dict(request, synthetic=False))

    def test_evidence(self):
        case = {
            "id": "trial",
            "task": "unit",
            "synthetic": True,
            "payload": {
                "price_minor": 500,
                "seller_coupon_minor": 0,
                "cost_minor": 100,
                "fixed_minor": 0,
                "fee_bp": 100,
            },
        }
        req = {
            "case": case,
            "question": "单件贡献",
            "scope": "synthetic",
            "version": "1",
        }
        events = [
            {
                "type": "item.completed",
                "item": {
                    "id": "a",
                    "type": "command_execution",
                    "command": "cat case.json",
                    "exit_code": 0,
                    "aggregated_output": json.dumps(case),
                },
            },
            {"type": "turn.completed"},
        ]
        self.assertEqual(close(req, events, None)["technical"], "blocked")
        self.assertRaises(ValueError, close, req, events[:-1], None)
        self.assertRaises(
            ValueError, close, dict(req, case=dict(case, id="swap")), events, None
        )

    def test_refusal_archive(self):
        case = {"id": "invalid", "task": "unit", "synthetic": True, "payload": {}}
        from execute_case import receipt

        with self.assertRaises((ValueError, KeyError)) as failure:
            receipt(case)

        def event(key, cmd, rc, data):
            return {
                "type": "item.completed",
                "item": {
                    "id": key,
                    "type": "command_execution",
                    "command": cmd,
                    "exit_code": rc,
                    "aggregated_output": json.dumps(data),
                },
            }

        refusal = {
            "status": "blocked",
            "reason": str(failure.exception),
            "external_write": False,
        }
        events = [
            event("read", "cat case.json", 0, case),
            event("reject", "execute_case.py case.json", 2, refusal),
            {"type": "turn.completed"},
        ]
        request = {"case": case}
        self.assertEqual(
            close(request, events, None)["rejections"][0]["raw"], json.dumps(refusal)
        )
        self.assertRaises(ValueError, close, request, events, refusal)
        events[1]["item"]["exit_code"] = 0
        self.assertRaises(ValueError, close, request, events, None)


if __name__ == "__main__":
    unittest.main()
