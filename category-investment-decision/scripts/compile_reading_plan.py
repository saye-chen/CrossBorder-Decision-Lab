#!/usr/bin/env python3
"""Compile a deterministic CIDM reading plan for a task.

P0/L0 kernel is always read first. Scene packs are chosen by the scenario tables
in SKILL.md (模式加载路径 / 场景路由). This script only selects files; it never
adds, removes or relaxes a professional rule.

Usage:
    python3 scripts/compile_reading_plan.py --mode card --scene link-reverse
    python3 scripts/compile_reading_plan.py --goal "比较这款产品进入美国和德国，预算5万选3个"

Output: JSON to stdout (deterministic ordering).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
REF = "references"

KERNEL = [
    f"{REF}/kernel/decision-kernel.md",
    f"{REF}/kernel/operating-manual.md",
    f"{REF}/professional-depth-governance.md",
]

MODES = {
    "card": [
        f"{REF}/scoring-model.md",
        f"{REF}/evidence-and-finance.md",
    ],
    "memo": [
        f"{REF}/scoring-model.md",
        f"{REF}/evidence-and-finance.md",
    ],
    "diligence": [
        f"{REF}/scoring-model.md",
        f"{REF}/evidence-and-finance.md",
        f"{REF}/report-template.md",
        f"{REF}/report-style-guide.md",
        f"{REF}/benchmark-priors.md",
        f"{REF}/source-routing.md",
        f"{REF}/supply-chain.md",
        f"{REF}/error-and-fallback.md",
    ],
}

SCENES = {
    "category-entry": [
        f"{REF}/selection-scenarios.md",
        f"{REF}/platform-playbooks.md",
        f"{REF}/country-localization.md",
        f"{REF}/voc-competitor-intelligence.md",
        f"{REF}/keyword-strategy.md",
    ],
    "link-reverse": [
        f"{REF}/link-reverse-analysis.md",
        f"{REF}/platform-playbooks.md",
        f"{REF}/voc-competitor-intelligence.md",
    ],
    "portfolio": [
        f"{REF}/portfolio-decision.md",
        f"{REF}/capital-portfolio-and-lifecycle.md",
        f"{REF}/candidate-funnel-and-cross-platform-validation.md",
    ],
    "country": [
        f"{REF}/country-localization.md",
        f"{REF}/country-calibration.md",
        f"{REF}/platform-country-cards.md",
    ],
    "platform": [
        f"{REF}/platform-playbooks.md",
        f"{REF}/platform-country-cards.md",
    ],
    "voc": [
        f"{REF}/voc-competitor-intelligence.md",
        f"{REF}/scoring-model.md",
    ],
    "keyword": [
        f"{REF}/keyword-strategy.md",
    ],
    "monitor": [
        f"{REF}/competitor-monitoring.md",
        f"{REF}/post-launch-playbook.md",
    ],
    "diagnose": [
        f"{REF}/post-launch-playbook.md",
        f"{REF}/product-line-playbook.md",
    ],
    "experiment": [
        f"{REF}/validation-playbooks.md",
        f"{REF}/post-launch-playbook.md",
        f"{REF}/pressure-test-matrix.md",
    ],
    "boutique": [
        f"{REF}/boutique-zero-to-one-operating-system.md",
        f"{REF}/seller-endowment-matching.md",
        f"{REF}/seller-operating-models-and-topologies.md",
    ],
    "seller-model": [
        f"{REF}/seller-operating-models-and-topologies.md",
        f"{REF}/seller-endowment-matching.md",
    ],
    "topology": [
        f"{REF}/seller-operating-models-and-topologies.md",
        f"{REF}/platform-playbooks.md",
        f"{REF}/country-localization.md",
    ],
    "opportunity": [
        f"{REF}/candidate-funnel-and-cross-platform-validation.md",
        f"{REF}/opportunity-signal-library.md",
        f"{REF}/opportunity-model-execution.md",
    ],
    "lifecycle": [
        f"{REF}/capital-portfolio-and-lifecycle.md",
        f"{REF}/post-launch-playbook.md",
    ],
}

# Scenario keywords are checked in this order; first match wins.
SCENE_KEYWORDS = [
    ("portfolio", ("组合", "预算", "选几个", "选 3", "排序", "多候选")),
    ("voc", ("评论", "差评", "QA", "VOC", "痛点", "空白")),
    ("keyword", ("关键词", "广告词", "词包", "否定词")),
    ("link-reverse", ("ASIN", "链接反查", "拆链接", "拆解这个", "商品链接")),
    ("monitor", ("监控", "告警", "月报", "竞品变化")),
    ("experiment", ("测款", "实验", "复盘", "放量", "清退", "Go/Stop")),
    ("boutique", ("精品型", "打爆", "从打样到放量", "0→1")),
    ("topology", ("多国多平台", "单国多平台", "多国单平台", "拓扑")),
    ("seller-model", ("无货源", "铺货", "精铺", "跟卖", "截流", "多店", "卖家玩法")),
    ("diagnose", ("老品", "为什么不增长", "SKU 缺口", "店铺补品", "变体扩展")),
    ("country", ("进入顺序", "哪个国家", "国家比较", "美国和", "德国", "日本站")),
    ("platform", ("平台比较", "哪个平台", "平台适配", "TikTok 还是")),
    ("opportunity", ("趋势", "正在增长", "候选发现", "批量发现", "选品任务")),
    ("lifecycle", ("追加", "收缩", "退出", "再进入", "资金释放", "维持")),
    ("category-entry", ("值得进入", "值不值得", "进入", "完整报告", "完整研究")),
]

DEEP_INTENT = ("详细报告", "完整报告", "专业报告", "投资报告", "尽调", "投委会", "多国家", "多国", "多平台", "重仓", "具体产品")


def infer_mode(goal: str, explicit: str | None) -> str:
    if explicit:
        return explicit
    lowered = goal.lower()
    if any(token in goal for token in DEEP_INTENT):
        return "diligence"
    if any(token in goal for token in ("快速", "初筛", "判断一下", "看一下")):
        return "card"
    return "memo"


def infer_scene(goal: str, explicit: str | None) -> str:
    if explicit:
        return explicit
    lowered = goal.lower()
    for scene, keywords in SCENE_KEYWORDS:
        for keyword in keywords:
            if keyword.lower() in lowered:
                return scene
    return "category-entry"


def compile_plan(mode: str, scene: str) -> dict:
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode}")
    if scene not in SCENES:
        raise ValueError(f"unknown scene: {scene}")
    must_read: list[str] = []
    for rel in KERNEL + MODES[mode] + SCENES[scene]:
        if rel not in must_read:
            must_read.append(rel)
    for rel in must_read:
        if not (SKILL_DIR / rel).is_file():
            raise FileNotFoundError(f"reading plan references a missing file: {rel}")
    return {
        "model_version": "CIDM-2026.07",
        "mode": mode,
        "scene": scene,
        "must_read": must_read,
        "always_on": f"{REF}/kernel/decision-kernel.md",
        "note": "L2 深度手册按需追加；未列出的文件不默认加载。压缩展示不降低专业标准。",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--goal", default="", help="用户原始目标文本（用于推断 mode 与 scene）")
    parser.add_argument("--mode", choices=sorted(MODES), help="显式指定交付层级")
    parser.add_argument("--scene", choices=sorted(SCENES), help="显式指定主场景")
    args = parser.parse_args(argv)

    mode = infer_mode(args.goal, args.mode)
    scene = infer_scene(args.goal, args.scene)
    plan = compile_plan(mode, scene)
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())