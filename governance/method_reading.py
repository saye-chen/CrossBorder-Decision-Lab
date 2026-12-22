"""Task-dependent passages. Missing or ambiguous headings stop the reader."""

import re
from load_materials import source, catalog, digest

DEFAULT = {
    "CIDM": "capital-portfolio-and-lifecycle|2. 输入合同",
    "CIM": "anomaly-detection-and-attribution|六步法",
    "PIPM": "advanced-product-walkthrough|从需求到验证",
    "SPPQ": "decision-models|1. 六类决定的共同顺序",
    "LTMA": "classification-certification-claims|认证与测试",
    "PPFC": "unit-economics-roas-and-price-recalculation|利润桥",
    "LIFD": "forecasting-replenishment|4. 连续衔接",
    "PLCO": "conversion-experiment-and-value|漏斗",
    "AAMO": "economics-and-budget-control|三本账与计算",
    "CAPM": "partnership-economics-cashflow|核心计算",
    "VLB": "commerce-decision|商业门槛",
    "MBCM": "channel-orchestration-and-resource-direction|冲突",
    "CIG": "cohort-retention|机制与计算",
    "COPO": "wp00-interface-inventory",
    "ECAE": "randomized-cluster-switchback-and-interference|个体与分层随机",
    "LCCA": "dynamic-facts-scope-and-conversion",
}
RULES = {
    "unit": ("PPFC", "unit-economics-roas-and-price-recalculation|保本传导"),
    "refund": (
        "PPFC",
        "input-evidence-and-reconciliation|5. 唯一订单与收入|8. 现金事件",
    ),
    "lots": ("PPFC", "mixed-batch-evaluation-contract|必测守恒"),
    "fx-settlement": (
        "PPFC",
        "input-evidence-and-reconciliation|8. 现金事件|9. 币税、单位和时间",
    ),
    "fx-forward": (
        "PPFC",
        "input-evidence-and-reconciliation|9. 币税、单位和时间|10. 缺失、冲突、过期和错误",
    ),
    "replenishment": (
        "LIFD",
        "forecasting-replenishment|2. 有效库存位置|3. 补货触发与数量|4. 连续衔接|7. 停止与降级",
    ),
    "coverage": ("LIFD", "forecasting-replenishment|4. 连续衔接|7. 停止与降级"),
    "ad-profit": ("AAMO", "economics-and-budget-control|三本账与计算|证据与反事实"),
    "product-test": ("PPFC", "unit-economics-roas-and-price-recalculation|保本传导"),
    "experiment": (
        "ECAE",
        "randomized-cluster-switchback-and-interference|个体与分层随机|干扰与溢出",
    ),
    "cluster-test": (
        "ECAE",
        "randomized-cluster-switchback-and-interference|集群随机与 Geo Holdout|干扰与溢出",
    ),
}


def passages(task, codes):
    owner, special = RULES[task]
    entries = catalog()
    result = {}
    for code in codes:
        stem, *titles = (special if code == owner else DEFAULT[code]).split("|")
        path = entries[code]["path"].split("/")[0] + "/references/" + stem + ".md"
        body = source(path)
        sections = re.split(r"(?m)(?=^#{2,6} )", body)
        picked = []
        for title in titles:
            matches = [
                s.strip()
                for s in sections
                if s.splitlines() and s.splitlines()[0].lstrip("# ") == title
            ]
            if len(matches) != 1 or len(matches[0].splitlines()) < 2:
                raise ValueError("missing or ambiguous passage " + path + " " + title)
            picked.extend(matches)
        text = "\n".join(picked) if titles else body
        result[code] = f"{code} {path} {digest(text)}\n{text}"
    return result
