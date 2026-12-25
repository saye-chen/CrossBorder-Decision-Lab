#!/usr/bin/env python3
"""Guard rails for the symmetric adjustment anchors in scoring-model.md."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORING = ROOT / "references" / "scoring-model.md"
KERNEL = ROOT / "references" / "kernel" / "decision-kernel.md"


class ScoringSymmetryTests(unittest.TestCase):
    def test_symmetric_down_adjust_anchors_exist(self):
        text = SCORING.read_text(encoding="utf-8")
        for token in (
            "对称下调锚点与修正上限",
            "仅有一类证据、或两类证据来自同一来源时不得上调",
            "反例抑制",
            "单维度由增强锚点产生的净修正不得超过 ±1 分",
            "全部维度净修正合计不得超过 ±2 分",
            "不得作用于加权总分或决策档位",
        ):
            self.assertIn(token, text)

    def test_weights_and_thresholds_are_unchanged(self):
        text = SCORING.read_text(encoding="utf-8")
        kernel = KERNEL.read_text(encoding="utf-8")
        for token in ("市场需求 | 20", "竞争可进入性 | 20", "利润空间 | 20", "内容传播 | 10", "供应链可控性 | 10", "风险可控性 | 10", "机会窗口 | 10"):
            self.assertIn(token, text)
        for token in ("80-100", "65-79.9", "50-64.9", "<50"):
            self.assertIn(token, kernel)

    def test_kernel_references_correction_cap(self):
        kernel = KERNEL.read_text(encoding="utf-8")
        self.assertIn("±1", kernel)
        self.assertIn("±2", kernel)


if __name__ == "__main__":
    unittest.main(verbosity=2)