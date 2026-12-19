"""Offline synthetic scenarios. Integer minor units unless using native starter schema."""

import json, sys, math
from pathlib import Path
from run_starter import TASKS, run, digest
from ledger_evidence import cost_book, integer, check
from skill_runtime import required_entries

OWNERS = {
    "refund": ["PPFC"],
    "unit": ["PPFC"],
    "lots": ["PPFC", "SPPQ"],
    "coverage": ["LIFD"],
    "experiment": ["AAMO", "ECAE"],
    **{k: v[1] for k, v in TASKS.items()},
}


def evaluate(task, d):
    if task in TASKS:
        check(d["source_class"] == "synthetic_fixture", "only synthetic")
        result = run(task, d)
        check(
            result["status"] == "proposed",
            str(result.get("errors", "missing or invalid inputs")),
        )
        return result
    if task == "refund":
        from datetime import date

        check(
            set(d) == {"order", "sold", "paid_minor", "cutoff", "events"}
            and d["order"],
            "refund scope",
        )
        sold = date.fromisoformat(d["sold"])
        end = date.fromisoformat(d["cutoff"])
        check(sold <= end, "future sale")
        seen = set()
        months = {}
        remaining = integer(d["paid_minor"])
        for event in d["events"]:
            check(
                set(event) == {"id", "order", "date", "amount_minor"}
                and event["id"]
                and event["id"] not in seen
                and event["order"] == d["order"],
                "refund identity",
            )
            seen.add(event["id"])
            check(sold <= date.fromisoformat(event["date"]) <= end, "refund window")
            month = event["date"][:7]
            amount = integer(event["amount_minor"])
            months[month] = months.get(month, 0) + amount
            remaining -= amount
            check(remaining >= 0, "over-refund")
        return dict(cash_refunds_minor=months, cohort_net_minor=remaining)
    if task == "lots":
        check(
            set(d) == {"events", "method", "currency"} and d["currency"] == "USD",
            "USD lots only",
        )
        issues, qty, balance = cost_book(d["events"], d["currency"], d["method"])
        check(bool(qty), "no issues")
        return dict(issues=dict(issues), units=dict(qty), remaining_minor=balance)
    if task == "unit":
        check(
            set(d)
            == set(
                "price_minor seller_coupon_minor cost_minor fixed_minor fee_bp".split()
            ),
            "unit fields",
        )
        price, coupon, cost, fixed, bp = [
            integer(d[k])
            for k in (
                "price_minor",
                "seller_coupon_minor",
                "cost_minor",
                "fixed_minor",
                "fee_bp",
            )
        ]
        check(price >= coupon and bp < 10000, "price or commission")

        # Commission on net paid rounded half-up. Search exact minimum at cent resolution.
        def profit(net):
            return net - (net * bp + 5000) // 10000 - cost - fixed

        lo, hi = 0, (cost + fixed + 1) * 10000
        while lo < hi:
            m = (lo + hi) // 2
            if profit(m) >= 0:
                hi = m
            else:
                lo = m + 1
        return dict(
            contribution_minor=profit(price - coupon), break_even_list_minor=lo + coupon
        )
    if task == "coverage":
        check(
            set(d) == {"opening", "floor", "demand", "sellable"}
            and len(d["demand"]) == len(d["sellable"]) > 0,
            "daily schedule",
        )
        stock = integer(d["opening"])
        floor = integer(d["floor"])
        path = []
        for demand, arrival in zip(d["demand"], d["sellable"]):
            stock += integer(arrival) - integer(demand)
            path.append(stock)
        return dict(
            closing_net_of_backlog=path,
            first_below_floor=next(
                (i for i, x in enumerate(path, 1) if x < floor), None
            ),
        )
    check(
        task == "experiment"
        and set(d) == {"randomized", "no_loss", "control", "treated"}
        and d["randomized"] is True
        and d["no_loss"] is True,
        "randomization or attrition",
    )
    rates = []
    var = 0
    for group in ("control", "treated"):
        y, n = map(integer, d[group])
        check(min(y, n - y) >= 10, "sparse arm")
        rates.append(y / n)
        var += rates[-1] * (1 - rates[-1]) / n
    diff = rates[1] - rates[0]
    return dict(
        risk_difference=diff,
        approx_wald95=[diff + s * 1.96 * math.sqrt(var) for s in (-1, 1)],
        scope="independent Bernoulli arms only; no attribution approval",
    )


def receipt(case):
    task = case["task"]
    check(
        set(case) == {"task", "payload", "id", "synthetic"}
        and case["synthetic"] is True
        and case["id"]
        and task in OWNERS,
        "scope",
    )
    value = evaluate(task, case["payload"])
    files = [
        Path(__file__),
        Path(__file__).with_name("ledger_evidence.py"),
        Path(__file__).with_name("run_starter.py"),
    ]
    return dict(
        status="review_required",
        task=task,
        owners=sorted(required_entries(OWNERS[task])),
        input_hash=digest(case),
        model_hash=digest([p.read_text() for p in files]),
        result=value,
        result_hash=digest(value),
        external_write=False,
        production_ready=False,
    )


def replay(case, observed):
    return digest(receipt(case)) == digest(observed)


def unique(pairs):
    check(len(pairs) == len(dict(pairs)), "duplicate key")
    return dict(pairs)


if __name__ == "__main__":
    try:
        case = json.loads(Path(sys.argv[1]).read_text(), object_pairs_hook=unique)
        print(json.dumps(receipt(case), ensure_ascii=False, allow_nan=False))
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        ArithmeticError,
        OSError,
    ) as exc:
        print(
            json.dumps(
                dict(status="blocked", reason=str(exc), external_write=False),
                ensure_ascii=False,
            )
        )
        sys.exit(2)
