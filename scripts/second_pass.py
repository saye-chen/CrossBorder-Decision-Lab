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
    if task == "unit":
        cost = d["cost_minor"] + d["fixed_minor"]

        def margin(net):
            return net - cost - rounded(dec(net) * d["fee_bp"] / 10000)

        point = r["break_even_list_minor"] - d["seller_coupon_minor"]
        if point < 0 or margin(point) < 0 or (point and margin(point - 1) >= 0):
            raise ValueError("minimum feasible cent")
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
        if len(r["approx_wald95"]) != 2 or not all(
            isclose(x, y, abs_tol=1e-12)
            for x, y in zip(r["approx_wald95"], [diff - half, diff + half])
        ):
            raise ValueError("interval mismatch")
        expected["risk_difference"] = diff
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
    elif task == "replenishment":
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
            months[month_of(row["date"])] += rounded(dec(row["amount_minor"]) / dec(row["rate"]))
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
    for key, v in expected.items():
        if (
            not isclose(v, r[key], abs_tol=1e-10, rel_tol=1e-12)
            if isinstance(v, float)
            else v != r[key]
        ):
            raise ValueError("recalculation mismatch: " + key)
    return sorted(expected)
