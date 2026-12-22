"""Independent identities for synthetic calculations. No import of primary models."""

from decimal import Decimal, ROUND_HALF_UP
from math import ceil, floor, isclose, sqrt
from itertools import accumulate
from collections import Counter
from datetime import date


def dec(x):
    return Decimal(str(x))


def rounded(x):
    return int(x.to_integral_value(rounding=ROUND_HALF_UP))


def month_of(value):
    posting_date = date.fromisoformat(value)
    return f"{posting_date.year:04d}-{posting_date.month:02d}"


def verify(task, data, result):
    d = data.get("data", data)
    r = result.get("metrics", result)
    expected = {}
    if task == "fx-forward":
        expected = sensitivity(d)
    elif task == "cluster-test":
        expected = cluster_check(d)
    elif task == "unit":
        cost = d["cost_minor"] + d["fixed_minor"]

        def margin(net):
            return net - cost - rounded(dec(net) * d["fee_bp"] / 10000)

        point = r["break_even_list_minor"] - d["seller_coupon_minor"]
        if point < 0 or margin(point) < 0 or (point and margin(point - 1) >= 0):
            raise ValueError("minimum feasible cent")
        expected["break_even_list_minor"] = point + d["seller_coupon_minor"]
        expected["contribution_minor"] = margin(
            d["price_minor"] - d["seller_coupon_minor"]
        )
    elif task == "refund":
        totals = Counter()
        for e in d["events"]:
            totals[month_of(e["date"])] += e["amount_minor"]
        expected.update(
            cash_refunds_minor=dict(totals),
            cohort_net_minor=d["paid_minor"] - sum(totals.values()),
        )
    elif task == "coverage":
        path = [
            d["opening"] + inflow - out
            for inflow, out in zip(accumulate(d["sellable"]), accumulate(d["demand"]))
        ]
        expected.update(
            closing_net_of_backlog=path,
            first_below_floor=next(
                (i + 1 for i, v in enumerate(path) if v < d["floor"]), None
            ),
        )
    elif task == "lots":
        # Cumulative issue interval intersected with each receipt interval.
        lots, issued, qty = [], Counter(), Counter()
        inbound = out = balance = 0
        for e in d["events"]:
            n = e["units"]
            if e["kind"] == "receipt":
                price = (
                    rounded(dec(e["source_minor"]) / dec(e["source_per_local"]))
                    + e["freight_minor"]
                )
                lots.append((inbound, inbound + n, price))
                inbound += n
                balance += price * n
            else:
                charge = (
                    sum(
                        max(0, min(end, out + n) - max(start, out)) * price
                        for start, end, price in lots
                    )
                    if d["method"] == "fifo"
                    else (2 * balance * n + inbound - out) // (2 * (inbound - out))
                )
                issued[e["order_id"]] += charge
                qty[e["order_id"]] += n
                balance -= charge
                out += n
        expected.update(issues=dict(issued), units=dict(qty), remaining_minor=balance)
    elif task == "experiment":
        a, n = d["control"]
        b, m = d["treated"]
        diff = (b * n - a * m) / (n * m)
        half = 1.96 * sqrt(a * (n - a) / n**3 + b * (m - b) / m**3)
        expected.update(
            risk_difference=diff,
            approx_wald95=[diff - half, diff + half],
            scope="independent Bernoulli arms only; no attribution approval",
        )
    elif task == "ad-profit":
        off_gross = ("discount", "refund", "chargeback", "tax")
        variable_cost = ("cogs", "fulfillment", "platform_fee", "service_cost")
        gross_adjustments = Decimal(0)
        expense = Decimal(0)
        spend = Decimal(0)
        counts = Counter(row["maturity"] for row in d)
        for row in d:
            if row["maturity"] == "excluded":
                continue
            gross_adjustments += dec(row["gross_revenue"]) - sum(
                dec(row[k]) for k in off_gross
            )
            expense += sum(dec(row[k]) for k in variable_cost)
            spend += dec(row["ad_spend"])
        pre = gross_adjustments - expense
        post = pre - spend
        display = lambda amount: round(float(amount), 6)
        # The historical field name also includes immature orders in provisional runs.
        counts.setdefault("immature", 0)
        for key in ("gross_revenue", *off_gross, *variable_cost):
            expected[key] = display(
                sum(dec(row[key]) for row in d if row["maturity"] != "excluded")
            )
        expected.update(
            currency=d[0]["currency"],
            rows=len(d),
            ad_contribution_margin_rate=display(post / gross_adjustments)
            if gross_adjustments
            else None,
            decision_limit="Do not validate Scale/Stop until immature orders settle"
            if counts["immature"]
            else None,
        )
        expected.update(
            ad_contribution_profit=display(post),
            ad_spend=display(spend),
            mature_net_revenue=display(gross_adjustments),
            pre_ad_contribution_profit=display(pre),
            maturity_counts=dict(counts),
            status="provisional" if counts["immature"] else "mature",
        )
    elif task == "product-test":
        total = lambda key: sum(map(dec, d[key].values()))
        margin = dec(d["price"]) * (1 - total("rates")) - total("variable_costs")
        units = ceil(total("fixed_costs") / margin) if margin > 0 else None
        clicks = ceil(units / dec(d["funnel"]["cvr"])) if units is not None else None
        expected.update(
            break_even_units=units,
            minimum_clicks=clicks,
            minimum_impressions=(
                ceil(clicks / dec(d["funnel"]["ctr"])) if clicks is not None else None
            ),
        )
        ctr, cvr = d["funnel"]["ctr"], d["funnel"]["cvr"]
        actual = d["funnel"].get("actual_impressions")
        expected.update(
            price=round(float(d["price"]), 2),
            fixed_costs=round(float(total("fixed_costs")), 2),
            fixed_cost_items={
                k: round(float(v), 2) for k, v in d["fixed_costs"].items()
            },
            variable_cost_items={
                k: round(float(v), 2) for k, v in d["variable_costs"].items()
            },
            variable_costs_per_unit=round(float(total("variable_costs")), 2),
            rates={k: round(float(v), 4) for k, v in d["rates"].items()},
            rate_total=round(float(total("rates")), 4),
            contribution_margin_per_unit=round(float(margin), 2),
            contribution_margin_pct=round(float(100 * margin / dec(d["price"])), 1),
            ctr=float(ctr),
            cvr=float(cvr),
            max_fixed_costs_at_given_impressions=None
            if actual is None
            else round(float(dec(actual) * dec(ctr) * dec(cvr) * max(margin, 0)), 2),
            decision_hint="STOP"
            if margin <= 0
            else "CONTINUE"
            if actual is not None and actual >= expected["minimum_impressions"]
            else "ITERATE",
        )
        if margin <= 0:
            expected["reason"] = (
                "Contribution margin is not positive under current assumptions."
            )
    elif task == "replenishment":
        expected.update(supply_check(d))
        step = dec(d["case_pack"])
        gap = dec(d["target_inventory_position"]) - dec(d["current_inventory_position"])
        cap = min(
            dec(d[k])
            for k in "supplier_capacity cash_capacity_units warehouse_capacity_units lifecycle_cap shelf_life_cap".split()
        )
        packs = (
            min(floor(cap / step), ceil(max(gap, dec(d["moq"])) / step))
            if gap > 0
            else 0
        )
        expected.update(
            safety_stock=round(
                d["target_demand_quantile"] - d["expected_protection_demand"], 6
            ),
            final_order_qty=float(step * packs),
        )
    elif task == "fx-settlement":
        # Build an independent cash ledger from inputs, not returned totals.
        months = Counter()
        for row in d["payments"]:
            months[month_of(row["date"])] += rounded(
                dec(row["amount_minor"]) / dec(row["rate"])
            )
        principal = d["invoice_minor"]
        paid = sum(row["amount_minor"] for row in d["payments"])
        open_source = principal - paid
        booking_rate = dec(d["booking_rate"])
        booked = rounded(dec(principal) / booking_rate)
        open_book = rounded(dec(open_source) / booking_rate)
        expected.update(
            cash_by_month=dict(months),
            open_source_minor=open_source,
            open_book_minor=open_book,
            fx_loss_minor=sum(months.values()) - (booked - open_book),
            book_minor=booked,
        )
    else:
        raise ValueError("no second pass")
    if r.keys() != expected.keys():
        raise ValueError(
            "unexpected or missing metrics: " + str(sorted(r.keys() ^ expected.keys()))
        )
    for key, v in expected.items():
        if not equivalent(v, r[key]):
            raise ValueError("recalculation mismatch: " + key)
    return sorted(expected)


def supply_check(d):
    from datetime import timedelta

    stages = (
        "supplier_confirmation",
        "production",
        "quality_release",
        "origin_handling",
        "main_haul",
        "customs",
        "inbound",
        "receiving_putaway",
    )
    labels = (
        "confirmed",
        "production_complete",
        "latest_release",
        "latest_ship",
        "main_haul_arrival",
        "customs_clear",
        "warehouse_arrival",
        "available_to_sell",
    )
    start = date.fromisoformat(d["order_date"])
    schedule = {"order_date": start.isoformat()}
    for key, offset in zip(labels, accumulate(d[k + "_days"] for k in stages)):
        schedule[key + "_date"] = (start + timedelta(days=offset)).isoformat()
    unknown, path = [], []
    missing = 0
    conservative = None
    stock = dec(d["opening_available"])
    for row in d["timeline"]:
        qty = dec(row["eligible_arrival"])
        stock += qty - sum(
            dec(row[k]) for k in ("demand", "reservation", "expected_loss")
        )
        floor_value = dec(row["protection_floor"])
        if qty and not (
            row.get("receipt_verified") is True
            and row.get("receipt_ref")
            and row.get("sellable_date")
        ):
            missing += qty
            unknown.append(row["period"])
        if stock - missing < floor_value and conservative is None:
            conservative = row["period"]
        path.append(
            dict(
                period=row["period"],
                projected_available=round(float(stock), 6),
                protection_floor=float(floor_value),
                gap=round(float(stock - floor_value), 6),
            )
        )
    schedule.update(unconfirmed_periods=unknown, conservative_break=conservative)
    first = next((p for p in path if p["gap"] < 0), None)
    return dict(
        schedule=schedule,
        timeline=path,
        first_break=first,
        status="ok",
        raw_order_qty=round(
            max(0, d["target_inventory_position"] - d["current_inventory_position"]), 6
        ),
        reorder_point=round(d["target_demand_quantile"], 6),
        continuity="fail" if first else "pass",
        decision="blocked"
        if first or (unknown and conservative is not None)
        else "pass",
    )


def sensitivity(d):
    from fractions import Fraction

    def convert(n, r):
        value = Fraction(n) / Fraction(str(r))
        return (2 * value.numerator + value.denominator) // (2 * value.denominator)

    n, h = d["principal_minor"], d["covered_minor"]
    a, b = map(lambda k: convert(n, d[k]), ("book_rate", "spot_rate"))
    c = convert(h, d["forward_rate"])
    scenarios = []
    for quote in d["stress_rates"]:
        x, y = convert(n, quote), convert(n - h, quote)
        scenarios.append(
            dict(unhedged=x, residual=y, payment=y + c, saving=x - (y + c))
        )
    return dict(
        book=a,
        spot=b,
        locked=c,
        remeasurement_loss=b - a,
        scenarios=scenarios,
        peak=c + convert(n - h, min(map(dec, d["stress_rates"]))),
    )


def cluster_check(d):
    from math import erf

    means = []
    variance = Decimal(0)
    for group in ("control", "treated"):
        v = [dec(x["events"]) / x["n"] for x in d["arms"][group]]
        n = len(v)
        mean = sum(v) / n
        means.append(float(mean))
        variance += sum((x - mean) ** 2 for x in v) / (n * (n - 1))
    lo, hi = 0.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if erf(mid / sqrt(2)) < 1 - 0.05 / d["comparisons"]:
            lo = mid
        else:
            hi = mid
    half = hi * sqrt(variance)
    delta = means[1] - means[0]
    return dict(
        cluster_rates=means,
        difference=delta,
        variance=float(variance),
        bonferroni95=[delta - half, delta + half],
        comparisons=d["comparisons"],
    )


def equivalent(x, y):
    if isinstance(x, dict):
        return (
            isinstance(y, dict)
            and x.keys() == y.keys()
            and all(equivalent(x[k], y[k]) for k in x)
        )
    if isinstance(x, list):
        return (
            isinstance(y, list)
            and len(x) == len(y)
            and all(equivalent(a, b) for a, b in zip(x, y))
        )
    if type(x) is int and type(y) is float:
        return x == y
    if isinstance(x, float):
        return type(y) in (int, float) and isclose(x, y, abs_tol=1e-10, rel_tol=1e-12)
    return type(x) is type(y) and x == y
