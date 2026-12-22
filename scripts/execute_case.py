"""Offline synthetic scenarios. Integer minor units unless using native starter schema."""

import json, sys, math
from pathlib import Path
from run_starter import TASKS, run, digest
from ledger_evidence import cost_book, integer, check
from skill_runtime import required_entries, ROOT
from second_pass import verify
from ledger_evidence import positive_rate, round_unit
from decimal import Decimal
from datetime import date

OWNERS = {
    "fx-forward": ["PPFC"],
    "cluster-test": ["ECAE"],
    "fx-settlement": ["PPFC", "SPPQ"],
    "refund": ["PPFC"],
    "unit": ["PPFC"],
    "lots": ["PPFC", "SPPQ"],
    "coverage": ["LIFD"],
    "experiment": ["AAMO", "ECAE"],
    **{k: v[1] for k, v in TASKS.items()},
}


def evaluate(task, d):
    if task in ("fx-forward", "cluster-test"):
        from scenario_models import payable, cluster

        return payable(d) if task == "fx-forward" else cluster(d)
    if task in TASKS:
        check(d["source_class"] == "synthetic_fixture", "only synthetic")
        result = run(task, d)
        check(
            result["status"] == "proposed",
            str(result.get("errors", "missing or invalid inputs")),
        )
        return result
    if task == "fx-settlement":
        check(
            set(d)
            == set("currency booked cutoff invoice_minor booking_rate payments".split())
            and d["currency"] in ("CNY", "EUR", "GBP")
            and isinstance(d["payments"], list),
            "foreign payable",
        )
        start, end = map(date.fromisoformat, (d["booked"], d["cutoff"]))
        outstanding = integer(d["invoice_minor"])
        check(start <= end and outstanding > 0, "invoice")
        rate = positive_rate(d["booking_rate"])
        book = round_unit(Decimal(outstanding) / rate)
        cash = {}
        seen = set()
        for row in d["payments"]:
            check(
                set(row) == {"id", "date", "rate", "amount_minor"}
                and isinstance(row["id"], str)
                and row["id"].strip() == row["id"]
                and row["id"]
                and row["id"] not in seen,
                "payment identity",
            )
            seen.add(row["id"])
            when = date.fromisoformat(row["date"])
            amount = integer(row["amount_minor"])
            check(start <= when <= end and 0 < amount <= outstanding, "payment scope")
            outstanding -= amount
            month = when.isoformat()[:7]
            cash[month] = cash.get(month, 0) + round_unit(
                Decimal(amount) / positive_rate(row["rate"])
            )
        remaining = round_unit(Decimal(outstanding) / rate)
        return dict(
            book_minor=book,
            cash_by_month=cash,
            open_source_minor=outstanding,
            open_book_minor=remaining,
            fx_loss_minor=sum(cash.values()) - (book - remaining),
        )
    if task == "refund":
        check(
            set(d) == {"order", "sold", "paid_minor", "cutoff", "events"}
            and isinstance(d["events"], list)
            and isinstance(d["order"], str)
            and d["order"].strip() == d["order"]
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
                and isinstance(event["id"], str)
                and event["id"].strip() == event["id"]
                and event["id"]
                and event["id"] not in seen
                and event["order"] == d["order"],
                "refund identity",
            )
            seen.add(event["id"])
            check(sold <= date.fromisoformat(event["date"]) <= end, "refund window")
            month = date.fromisoformat(event["date"]).isoformat()[:7]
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
        and isinstance(case["payload"], dict)
        and isinstance(case["id"], str)
        and case["id"].strip()
        and task in OWNERS,
        "scope",
    )
    value = evaluate(task, case["payload"])
    files = [
        Path(__file__),
        Path(__file__).with_name("scenario_models.py"),
        Path(__file__).with_name("second_pass.py"),
        Path(__file__).with_name("skill_runtime.py"),
        Path(__file__).with_name("ledger_evidence.py"),
        Path(__file__).with_name("run_starter.py"),
    ]
    if task in TASKS:
        files.append(ROOT / TASKS[task][0])
    return dict(
        cross_checked=verify(task, case["payload"], value),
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


def save(path, data):
    """Publish only a complete receipt, without replacing existing evidence."""
    import os
    import tempfile

    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
    if ROOT in path.resolve().parents:
        raise ValueError("store evidence outside the checkout")
    fd, pending = tempfile.mkstemp(prefix=".receipt-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        # The temporary file lives on the same filesystem; linking is exclusive.
        os.link(pending, path)
    finally:
        os.unlink(pending)


if __name__ == "__main__":
    try:
        case = json.loads(Path(sys.argv[1]).read_text(), object_pairs_hook=unique)
        record = receipt(case)
        if len(sys.argv) == 5 and sys.argv[2] == "--delay":
            from prepare_session import delay_bounds

            print(
                json.dumps(
                    delay_bounds(case, int(sys.argv[3]), int(sys.argv[4])),
                    ensure_ascii=False,
                )
            )
            sys.exit(0)
        if len(sys.argv) > 2:
            if len(sys.argv) != 4 or sys.argv[2] != "--save":
                raise ValueError("expected --save NEW_FILE")
            save(Path(sys.argv[3]), dict(case=case, receipt=record))
        print(json.dumps(record, ensure_ascii=False, allow_nan=False))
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
