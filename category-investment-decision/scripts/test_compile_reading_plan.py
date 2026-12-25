#!/usr/bin/env python3
"""Tests for compile_reading_plan and the L0 decision kernel consistency."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "compile_reading_plan.py"
KERNEL = SKILL_DIR / "references" / "kernel" / "decision-kernel.md"
SKILL = SKILL_DIR / "SKILL.md"


class ReadingPlanTests(unittest.TestCase):
    def run_plan(self, *args: str) -> dict:
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

    def test_every_mode_and_scene_resolves_to_existing_files(self):
        sys.path.insert(0, str(SKILL_DIR / "scripts"))
        import compile_reading_plan as plan

        for mode in plan.MODES:
            for scene in plan.SCENES:
                result = plan.compile_plan(mode, scene)
                for rel in result["must_read"]:
                    self.assertTrue((SKILL_DIR / rel).is_file(), rel)
                self.assertEqual(result["must_read"][0], plan.KERNEL[0])

    def test_deep_intent_routes_to_diligence(self):
        result = self.run_plan("--goal", "给我完整报告：宠物饮水机进入美国 Amazon")
        self.assertEqual(result["mode"], "diligence")
        self.assertIn("references/report-template.md", result["must_read"])

    def test_portfolio_goal_routes_to_portfolio_scene(self):
        result = self.run_plan("--goal", "比较这 8 个候选，预算 5 万，只选 3 个")
        self.assertEqual(result["scene"], "portfolio")
        self.assertIn("references/portfolio-decision.md", result["must_read"])

    def test_unknown_scene_or_mode_is_rejected(self):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--mode", "nope"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)


class KernelConsistencyTests(unittest.TestCase):
    """Rules may live in SKILL.md or the L0 kernel/manual, never both drifting."""

    def test_invariants_match_skill(self):
        kernel = KERNEL.read_text(encoding="utf-8")
        manual = (SKILL_DIR / "references" / "kernel" / "operating-manual.md").read_text(encoding="utf-8")
        skill = SKILL.read_text(encoding="utf-8")
        corpus = "\n".join((skill, kernel, manual))
        for token in (
            "CIDM-2026.07",
            "门槛红线 → 生命周期动作上限 → 分数档位 → 已确认卖家资源约束",
            "市场需求 20",
            "竞争可进入性 20",
            "利润空间 20",
            "内容传播 10",
            "供应链可控性 10",
            "风险可控性 10",
            "机会窗口 10",
            "80-100",
            "65-79.9",
            "50-64.9",
            "<50",
            "controlled pilot",
        ):
            self.assertIn(token, corpus, f"rule corpus missing {token}")
        self.assertIn("CIDM-2026.07", skill)

    def test_kernel_stays_small(self):
        self.assertLessEqual(len(KERNEL.read_text(encoding="utf-8").encode("utf-8")), 16 * 1024)
        self.assertLessEqual(len(SKILL.read_text(encoding="utf-8").encode("utf-8")), 18 * 1024)

    def test_skill_routes_kernel_and_reading_plan(self):
        skill = SKILL.read_text(encoding="utf-8")
        self.assertIn("references/kernel/decision-kernel.md", skill)
        self.assertIn("references/kernel/operating-manual.md", skill)
        self.assertIn("scripts/compile_reading_plan.py", skill)

    def test_manual_keeps_migrated_sections(self):
        manual = (SKILL_DIR / "references" / "kernel" / "operating-manual.md").read_text(encoding="utf-8")
        for heading in (
            "## 模式加载路径",
            "## 场景路由",
            "## 必读资源",
            "## 执行结束自检",
            "## 跨域边界与双向数据交换",
            "## 连续追问与报告演进硬约束",
        ):
            self.assertIn(heading, manual, heading)


if __name__ == "__main__":
    unittest.main(verbosity=2)