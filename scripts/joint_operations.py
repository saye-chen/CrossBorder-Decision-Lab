"""Read-only scenario accounting. Decisions remain with the professional owners."""

from datetime import date, timedelta
from decimal import Decimal
from math import ceil
from hashlib import sha256
import json


def digest(data):
    return sha256(
        json.dumps(
            data, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def money(v):
    x = Decimal(str(v))
    if not x.is_finite():
        raise ValueError("nonfinite amount")
    return x


def units(n):
    if type(n) != int or n < 0:
        raise ValueError("non-negative integer units required")
    return n


def reconcile(results):
    a, m, c, d, v, f = (results[k] for k in ("D09", "D12", "D10", "D01", "D11", "D06"))
    if (
        a["status"] != "mature"
        or a["currency"] != m["currency"]
        or a["currency"] != f["reporting_currency"]
    ):
        raise ValueError("incomparable economics")
    fixed = d["fixed_cost_items"]
    costs = m["cost_waterfall"]
    checks = [
        (a["gross_revenue"], m["gross_revenue"]),
        (a["mature_net_revenue"], m["net_revenue"]),
        (c["sample_burn_and_pulse"]["total_sample_burn_cost"], fixed["samples"]),
        (fixed["test_ads"], a["ad_spend"]),
        (a["ad_spend"], costs["channel_cost"]),
        (
            money(fixed["samples"]) + money(fixed["creative"]),
            costs["campaign_fixed_cost"],
        ),
        (v["batch_fixed_costs"], costs["campaign_fixed_cost"]),
        (money(v["actual_cpa"]) * a["rows"], a["ad_spend"]),
        (money(v["contribution_margin"]) * a["rows"], a["pre_ad_contribution_profit"]),
        (
            money(d["contribution_margin_per_unit"]) * a["rows"],
            a["pre_ad_contribution_profit"],
        ),
        (-money(f["timeline"][0]["net_cash"]), d["fixed_costs"]),
    ]
    for src, dst in (
        ("cogs", "cogs"),
        ("fulfillment", "fulfillment"),
        ("platform_fee", "platform_fees"),
        ("refund", "refunds"),
        ("service_cost", "service_cost"),
        ("tax", "tax"),
        ("discount", "merchant_discount"),
    ):
        checks.append((a[src], costs[dst]))
    bridge = {
        "pre_ad": money(a["pre_ad_contribution_profit"]),
        "ads": -money(a["ad_spend"]),
        "samples": -money(fixed["samples"]),
        "creative": -money(fixed["creative"]),
        "offers": -money(costs["offer_cost"]),
    }
    checks.extend(
        [
            (sum(bridge.values()), m["campaign_contribution"]),
            (bridge["pre_ad"] + bridge["ads"], a["ad_contribution_profit"]),
        ]
    )
    if any(abs(money(x) - money(y)) > Decimal("0.005") for x, y in checks):
        raise ValueError("expense or funding mismatch")
    return {k: str(x) for k, x in bridge.items()}


def demand(organic, paid, creator, overlap):
    # Overlap counts only creator orders already present in the disjoint base.
    if units(overlap) > min(units(creator), units(organic) + units(paid)):
        raise ValueError("impossible overlap")
    return organic + paid + creator - overlap


def project(rows, opening, samples, price, refund_rate, hold=False):
    available = units(opening) - units(samples)
    if (
        available < 0
        or money(price) <= 0
        or not 0 <= money(refund_rate) <= 1
        or not rows
    ):
        raise ValueError("invalid plan")
    daily = []
    held = 0
    low = available
    for i, row in enumerate(rows):
        if i and date.fromisoformat(row["date"]) != date.fromisoformat(
            rows[i - 1]["date"]
        ) + timedelta(days=1):
            raise ValueError("calendar gap")
        date.fromisoformat(row["date"])
        need = demand(row["organic"], row["paid"], row["creator"], row["overlap"])
        inbound = units(row["arrival"])
        if hold:
            held += inbound
        else:
            available += inbound
        shipped = min(available, need)
        available -= shipped
        low = min(low, available)
        daily.append(
            dict(
                date=row["date"],
                demand=need,
                shipped=shipped,
                lost=need - shipped,
                closing=available,
                held=held,
            )
        )
    shipped = sum(r["shipped"] for r in daily)
    lost = sum(r["lost"] for r in daily)
    return dict(
        daily=daily,
        shipped=shipped,
        lost=lost,
        lost_gross=str(lost * money(price)),
        minimum_available=low,
        expected_net=str(shipped * money(price) * (1 - money(refund_rate))),
        held=held,
        closing=available,
    )


def lifetime(initial, retention, filter_margin, monthly_discount, months):
    if retention is None:
        return None
    r = money(retention)
    rate = money(monthly_discount)
    if not 0 <= r <= 1 or rate < 0:
        raise ValueError("invalid cohort assumptions")
    return str(
        (
            money(initial)
            + sum(
                money(filter_margin) * (r / (1 + rate)) ** n
                for n in range(1, units(months) + 1)
            )
        ).quantize(Decimal(".0001"))
    )


def screen(status):
    if status == "passed":
        return "passed"
    if status == "review_required":
        return "not_evaluated"
    return "blocked"


def compare(options):
    # One option per counterfactual. Never pool cash or inventory across alternatives.
    feasible = [x for x in options if not x["constraints"]]
    eligible = [
        x
        for x in feasible
        if all(g == "passed" for g in x["gates"].values()) and x["gates"]
    ]

    def best(group):
        return (
            max(group, key=lambda x: (money(x["profit"]), -x["lost"], x["name"]))[
                "name"
            ]
            if group
            else None
        )

    return dict(
        options=options,
        operational_best=best(feasible),
        review_candidate=best(eligible),
        external_write=False,
    )


def handoffs(results, scope, cycle, revision, prior=None):
    if not scope or not cycle or revision != (prior["revision"] + 1 if prior else 1):
        raise ValueError("invalid revision")
    if prior and (prior["scope"], prior["cycle"]) != (scope, cycle):
        raise ValueError("mixed scope")
    packets = {}
    for i in range(1, 15):
        owner = f"D{i:02d}"
        result = results[owner]
        if result is None:
            raise ValueError("missing result")
        packets[owner] = digest(
            dict(
                version=1,
                scope=scope,
                cycle=cycle,
                revision=revision,
                owner=owner,
                result=result,
                external_write=False,
            )
        )
    return dict(
        scope=scope,
        cycle=cycle,
        revision=revision,
        previous=digest(prior) if prior else None,
        packets=packets,
        external_write=False,
    )
