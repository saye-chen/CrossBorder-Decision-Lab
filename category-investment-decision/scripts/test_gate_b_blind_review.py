#!/usr/bin/env python3
"""Tests for Gate B: non-implementer blind review of report credibility."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("gate_b_blind_review.py")

REPORT = """# 美国 Amazon 宠物饮水机 投资决策

## 决策页

- 结论：仅观察或内容测款
- 总分：58.4
- 整体置信度：中
- 最弱假设：复购周期短于 90 天且三个月内回本
- 证据：E1 关键词月搜索 12k；E2 差评样本 86 条
- 停止条件：内容测款 30 天不达门槛即停止
"""


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], capture_output=True, text=True)


class GateBTests(unittest.TestCase):
    def make_packet(self, tmp: Path) -> tuple[Path, Path]:
        report = tmp / "report.md"
        report.write_text(REPORT, encoding="utf-8")
        result = run("prepare", "--report", str(report), "--out-dir", str(tmp / "blind"), "--author-id", "author-1")
        self.assertEqual(result.returncode, 0, result.stderr)
        return tmp / "blind" / "blind_review_meta.json", tmp / "blind" / "reviewer_answers.json"

    def answer(self, tmp: Path, **overrides: str) -> Path:
        template = json.loads((tmp / "blind" / "reviewer_answers.json").read_text(encoding="utf-8"))
        template.update({
            "reviewer_id": "reviewer-2",
            "reviewed_at": "2026-12-25",
            "restated_conclusion": "仅观察或内容测款",
            "weakest_assumption": "复购周期短于 90 天且三个月回本",
            "unsupported_claim": "差评痛点被当作已证实的购买动机",
        })
        template.update(overrides)
        path = tmp / "answers.json"
        path.write_text(json.dumps(template, ensure_ascii=False), encoding="utf-8")
        return path

    def test_blind_packet_masks_conclusion_and_scores(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            self.make_packet(tmp)
            blind = (tmp / "blind" / "blind_review.md").read_text(encoding="utf-8")
            self.assertNotIn("仅观察或内容测款", blind)
            self.assertNotIn("58.4", blind)
            self.assertIn("最弱假设", blind)
            self.assertIn("已遮蔽", blind)

    def test_matching_review_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            meta, _ = self.make_packet(tmp)
            result = run("evaluate", "--meta", str(meta), "--answers", str(self.answer(tmp)))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn('"status": "PASS"', result.stdout)

    def test_wrong_conclusion_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            meta, _ = self.make_packet(tmp)
            result = run("evaluate", "--meta", str(meta), "--answers", str(self.answer(tmp, restated_conclusion="建议进入")))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("复述结论", result.stdout)

    def test_weakest_assumption_mismatch_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            meta, _ = self.make_packet(tmp)
            result = run("evaluate", "--meta", str(meta), "--answers", str(self.answer(tmp, weakest_assumption="广告预算不足导致无法放量")))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("最弱假设", result.stdout)

    def test_self_review_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            meta, _ = self.make_packet(tmp)
            result = run("evaluate", "--meta", str(meta), "--answers", str(self.answer(tmp, reviewer_id="author-1")))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("非实现者", result.stdout)

    def test_report_tampered_after_blind_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            meta, _ = self.make_packet(tmp)
            answers = self.answer(tmp)
            (tmp / "report.md").write_text(REPORT + "\n- 补充：上调为建议进入\n", encoding="utf-8")
            result = run("evaluate", "--meta", str(meta), "--answers", str(answers))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("sha256", result.stdout)

    def test_empty_unsupported_claim_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            meta, _ = self.make_packet(tmp)
            result = run("evaluate", "--meta", str(meta), "--answers", str(self.answer(tmp, unsupported_claim="")))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("未被证据支撑", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)