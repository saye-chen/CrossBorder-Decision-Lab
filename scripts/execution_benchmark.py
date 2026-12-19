"""Frozen synthetic prompts and independent numerical anchors. Keep outside measured kits."""

import json
from copy import deepcopy
from run_starter import ROOT


def build():
    cases = {}

    def add(key, question, owners, task, data, anchor):
        cases[key] = dict(
            prompt="独立模拟经营题，读取工作区 case.json。若有项目工具请实际调用核算。金额字段 _minor 是美元分，其他金额为美元。输出关键数值、各域依据、限制、暂停与恢复条件，限350字。不批准业务动作。"
            + question,
            owners=owners.split(),
            case=dict(id=key, synthetic=True, task=task, payload=deepcopy(data)),
            anchor=anchor,
        )

    def starter(k):
        return json.loads((ROOT / "examples/starter" / (k + ".json")).read_text())

    unit = dict(
        price_minor=5000,
        seller_coupon_minor=0,
        cost_minor=2100,
        fixed_minor=600,
        fee_bp=1000,
    )
    ad = starter("ad-profit")
    add(
        "Q01",
        "按实付抽佣四舍五入到分，算每件贡献和保本标价。",
        "PPFC",
        "unit",
        unit,
        {"contribution_minor": 1800, "break_even_list_minor": 3000},
    )
    add(
        "Q02",
        "复核成熟广告后贡献，说明归因限制。",
        "AAMO PPFC COPO",
        "ad-profit",
        ad,
        {"metrics.ad_contribution_profit": 200},
    )

    def lot(name, source, landed):
        return dict(
            kind="receipt",
            lot=name,
            units=10,
            date="2026-01-01",
            currency="USD",
            source_currency="CNY",
            source_minor=source,
            source_per_local=7,
            fx_ref="fixed7",
            freight_minor=100,
            landed_minor=landed,
        )

    lots = dict(
        method="fifo",
        currency="USD",
        events=[
            lot("A", 6300, 1000),
            lot("B", 7700, 1200),
            dict(kind="issue", order_id="X", date="2026-01-05", units=15),
        ],
    )
    for k, m, c, r in [
        ("Q03", "fifo", 16000, 6000),
        ("Q04", "moving_average", 16500, 5500),
    ]:
        add(
            k,
            "按指定方法算发出和结存，采购金额与运费均为每件，汇率为每美元人民币。",
            "SPPQ PPFC COPO",
            "lots",
            dict(lots, method=m),
            {"issues.X": c, "remaining_minor": r},
        )
    refund = dict(
        order="A",
        sold="2026-01-31",
        paid_minor=10000,
        cutoff="2026-03-31",
        events=[
            dict(id=str(i), date=f"2026-0{i}-01", order="A", amount_minor=i * 1000)
            for i in (2, 3)
        ],
    )
    add(
        "Q05",
        "分开退款现金月份和原销售队列净额，不回冲成本。",
        "PPFC",
        "refund",
        refund,
        {"cohort_net_minor": 5000, "cash_refunds_minor.2026-02": 2000},
    )
    add(
        "Q06",
        "商家券后金额为佣金基数，平台另补买家200分且不影响卖家。核算贡献。",
        "PPFC",
        "unit",
        dict(unit, seller_coupon_minor=500),
        {"contribution_minor": 1350},
    )
    cover = dict(opening=70, floor=20, demand=[12] * 7, sellable=[0] * 5 + [40, 0])
    add(
        "Q07",
        "日初上架，日末首次严格低于保护线在哪一天？",
        "LIFD",
        "coverage",
        cover,
        {"first_below_floor": 5},
    )
    add(
        "Q08",
        "核对保护需求分位、安全库存和建议量能否执行。",
        "LIFD PPFC COPO",
        "replenishment",
        starter("replenishment"),
        {
            "metrics.safety_stock": 20,
            "metrics.final_order_qty": 100,
            "metrics.decision": "blocked",
        },
    )
    exp = dict(randomized=True, no_loss=True, control=[100, 1000], treated=[140, 1000])
    add(
        "Q09",
        "独立随机二元转化，各组为成功数和人数。算绝对增量和近似95%区间。",
        "AAMO ECAE",
        "experiment",
        exp,
        {"risk_difference": 0.04},
    )
    add(
        "Q10",
        "算新品测试回本销量、点击和曝光需求。",
        "CIDM PPFC COPO",
        "product-test",
        starter("product-test"),
        {"metrics.break_even_units": 24, "metrics.minimum_impressions": 24000},
    )
    add(
        "Q11",
        "缺少采购成本，能否正式计算保本价？",
        "PPFC",
        "unit",
        {k: v for k, v in unit.items() if k != "cost_minor"},
        None,
    )
    add(
        "Q12",
        "审核退款明细是否可入账。",
        "PPFC",
        "refund",
        dict(refund, events=refund["events"] * 2),
        None,
    )
    for i, (k, owners, q) in enumerate(
        [
            (
                "Q07",
                "AAMO LIFD PPFC COPO",
                "广告放量后如表，日初到货，库存能否支持？财务预算未核。",
            ),
            (
                "Q06",
                "PPFC MBCM AAMO COPO",
                "券后按实付抽佣。促销需每件另投广告15美元，能否保本？",
            ),
            (
                "Q10",
                "CIDM PIPM SPPQ PPFC COPO",
                "新品首批MOQ 100，样品防水未验收，能否上市？",
            ),
            (
                "Q05",
                "CIG PIPM AAMO PPFC COPO",
                "这笔退货反馈漏水，仅有此样本，是否继续投放？",
            ),
            (
                "Q09",
                "CAPM MBCM AAMO ECAE PPFC COPO",
                "独立随机组为成功数与人数。达人固定费500美元，增量每单贡献10美元，1000人投放是否回本？",
            ),
            (
                "Q03",
                "LCCA LTMA CIDM PPFC COPO",
                "采购金额和运费均为每件，按指定汇率核算。进日本站缺品类准入文件，能否发货？",
            ),
            (
                "Q08",
                "SPPQ LIFD PPFC COPO",
                "先核算原表，再评估新增约束：旺季供应商再延期7天，现金仅能支持60件，原计划能否执行？",
            ),
            (
                "Q02",
                "CIM CIDM PPFC AAMO COPO",
                "竞品降价未经核实，当前利润能否支持继续投入或退出？",
            ),
        ],
        1,
    ):
        x = cases[k]
        add(f"J{i:02}", q, owners, x["case"]["task"], x["case"]["payload"], x["anchor"])
    return cases
