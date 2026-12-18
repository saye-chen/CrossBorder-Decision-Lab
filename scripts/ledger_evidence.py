"""Reconcile independent ledgers in integer minor units. Two-decimal currencies only."""

from collections import Counter, deque
from datetime import date, datetime, timedelta
from decimal import Decimal as D, ROUND_HALF_UP


def check(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value):
    check(type(value) is int and value >= 0, "expected nonnegative integer")
    return value


def round_unit(value):
    return int(value.quantize(D("1"), rounding=ROUND_HALF_UP))


def positive_rate(value):
    try:
        rate = D(str(value))
    except ArithmeticError as exc:
        raise ValueError("invalid exchange rate") from exc
    check(rate.is_finite() and rate > 0, "invalid exchange rate")
    return rate


def cost_book(events, currency, method):
    """Chronological receipts and issues. Preserve residual cents until exhaustion."""
    check(method in ("fifo", "moving_average"), "unknown costing policy")
    balance = units = 0
    queue = deque()
    seen = set()
    issues = Counter()
    quantities = Counter()
    last = date.min
    for e in events:
        current = date.fromisoformat(e["date"])
        check(current >= last, "cost events out of sequence")
        last = current
        qty = integer(e["units"])
        check(qty > 0, "empty movement")
        if e["kind"] == "receipt":
            key = e["lot"]
            check(key and key not in seen, "duplicate lot")
            seen.add(key)
            check(
                e["currency"] == currency and e["fx_ref"] and e["source_currency"],
                "lot FX scope",
            )
            check(
                e["source_currency"] in ("CNY", "USD", "EUR", "GBP"),
                "unsupported purchase currency",
            )
            rate = positive_rate(e["source_per_local"])
            check(
                e["source_currency"] != currency or rate == 1,
                "domestic rate must be one",
            )
            cost = round_unit(D(integer(e["source_minor"])) / rate) + integer(
                e["freight_minor"]
            )
            check(cost == integer(e["landed_minor"]), "landed cost or FX mismatch")
            queue.append([key, qty, cost])
            balance += qty * cost
            units += qty
            continue
        check(e["kind"] == "issue" and qty <= units, "issue exceeds stock")
        oid = e["order_id"]
        if method == "fifo":
            cost = 0
            left = qty
            while left:
                lot = queue[0]
                if "lot" in e:
                    check(e["lot"] == lot[0], "FIFO lot mismatch")
                used = min(left, lot[1])
                cost += used * lot[2]
                left -= used
                lot[1] -= used
                if not lot[1]:
                    queue.popleft()
        else:
            cost = round_unit(D(balance) * qty / units)
        if "issued_minor" in e:
            check(cost == integer(e["issued_minor"]), "issue cost mismatch")
        issues[oid] += cost
        quantities[oid] += qty
        balance -= cost
        units -= qty
    return issues, quantities, balance


def audit(meta, tables, ev):
    orders, settlement, costs, ads = (
        tables[k] for k in ("orders", "settlement", "costs", "ads")
    )
    for k in (
        "account",
        "marketplace",
        "sku",
        "currency",
        "start",
        "end",
        "profile",
        "attribution_window",
        "as_of_time",
        "source_class",
    ):
        check(ev["scope"][k] == meta[k], "ledger scope mismatch: " + k)
    check(
        meta["currency"] in ("USD", "GBP", "EUR", "CNY"),
        "unsupported minor-unit currency",
    )
    if meta["source_class"] != "synthetic_fixture":
        check(
            ev.get("tenant_id") == meta.get("tenant_id")
            and not ev["source_ref"].startswith("synthetic:"),
            "tenant or source mismatch",
        )
    check(ev["version"] and ev["source_ref"], "missing ledger version or source")
    if meta["source_class"] != "synthetic_fixture" or "fx_book" in ev:
        for e in ev["movements"]:
            if e["kind"] != "receipt":
                continue
            quote = ev["fx_book"][e["fx_ref"]]
            check(
                quote["source_currency"] == e["source_currency"]
                and quote["currency"] == e["currency"]
                and positive_rate(quote["source_per_local"])
                == positive_rate(e["source_per_local"])
                and date.fromisoformat(quote["effective"])
                <= date.fromisoformat(e["date"])
                <= date.fromisoformat(quote["expires"])
                and quote["source_ref"],
                "lot currency, validity or reference mismatch",
            )
    issued, qty, residual = cost_book(ev["movements"], meta["currency"], ev["method"])
    check(
        orders.keys() == issued.keys() == ev["price_book"].keys(),
        "ledger order coverage",
    )
    cutoff = datetime.fromisoformat(meta["as_of_time"]).date()
    end = date.fromisoformat(meta["end"])
    coverage = date.fromisoformat(ev["refunds_through"])
    check(end <= coverage <= cutoff, "refund coverage outside observation scope")
    refunds = Counter()
    late = 0
    seen = set()
    for event in ev["refunds"]:
        oid = event["order_id"]
        posted = date.fromisoformat(event["posted"])
        check(
            event["id"] and event["id"] not in seen and oid in orders,
            "duplicate or orphan refund",
        )
        seen.add(event["id"])
        check(
            event["currency"] == meta["currency"]
            and orders[oid]["date"] == event["order_date"]
            and date.fromisoformat(event["order_date"]) <= posted <= coverage,
            "refund scope or date",
        )
        value = integer(event["minor"])
        refunds[oid] += value
        if posted > end:
            late += value
    for oid, o in orders.items():
        price = ev["price_book"][oid]
        check(
            int(o["quantity"]) == qty[oid]
            and o["gross_revenue"] * 100 == qty[oid] * integer(price["unit"]),
            "quantity or price mismatch",
        )
        check(issued[oid] == costs[oid]["cogs"] * 100, "order lot cost mismatch")
        check(
            o["discount"] * 100 == integer(price["coupon"]) + integer(price["deal"])
            and o["tax"] * 100 == integer(price["tax"]),
            "promotion or tax mismatch",
        )
        check(refunds[oid] == settlement[oid]["refund"] * 100, "refund event mismatch")
    for event in ev["movements"]:
        check(date.fromisoformat(event["date"]) <= end, "cost record after window")
        if event["kind"] == "issue":
            check(
                event["date"] == orders[event["order_id"]]["date"],
                "issue cohort mismatch",
            )
    allocations = {}
    for pool in ev["pools"]:
        key = pool["campaign"], pool["date"]
        amounts = pool["allocations"]
        check(
            key not in allocations
            and key in ads
            and pool["currency"] == meta["currency"],
            "pool scope",
        )
        check(
            sum(integer(v) for v in amounts.values()) + integer(pool["unallocated"])
            == integer(pool["spend"]),
            "pool not conserved",
        )
        check(
            amounts[meta["sku"]] == ads[key]["ad_spend"] * 100,
            "allocated ad spend mismatch",
        )
        allocations[key] = pool
    check(ads.keys() == allocations.keys(), "missing spend evidence")
    attributed = Counter()
    unique = {}
    touches = set()
    outside = 0
    for claim in ev["claims"]:
        oid = claim["order_id"]
        key = claim["campaign"], claim["date"]
        check(
            key in ads and oid in orders and (oid, key) not in touches,
            "duplicate or unknown claim",
        )
        touches.add((oid, key))
        o = orders[oid]
        lag = integer(claim["lag"])
        check(
            o["date"] == key[1] and lag < int(meta["attribution_window"][:-1]),
            "claim date or window",
        )
        value = integer(claim["minor"])
        check(
            value == (o["gross_revenue"] - o["discount"] - o["tax"]) * 100,
            "claim basis mismatch",
        )
        check(integer(claim["original_window"]) > 0, "invalid original window")
        if lag >= claim["original_window"]:
            outside += 1
        attributed[key] += value
        unique[oid] = value
    for key, row in ads.items():
        check(
            attributed[key] == row["attributed_sales"] * 100,
            "unsubstantiated claim amount",
        )
    return dict(
        method=ev["method"],
        version=ev["version"],
        remaining_cost_minor=residual,
        late_refund_minor=late,
        refund_mature=coverage >= end + timedelta(days=integer(ev["refund_days"])),
        overlapping_minor=sum(attributed.values()) - sum(unique.values()),
        beyond_original_window=outside,
        incremental_sales=None,
    )
