"""Synthetic only. Run from repository root with Python 3.12 and an empty output folder."""

import csv, json, random, sys, copy, sqlite3
from datetime import date, timedelta
from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP

import reconcile_reports as rr
from run_starter import run
from stress_fixture_adapter import adapt
from portfolio_audit import portfolio

out = Path(sys.argv[1]).resolve()
if rr.ROOT in out.parents or out == rr.ROOT:
    raise ValueError("use external output")
out.mkdir(mode=0o700)
root = out / "generated"
root.mkdir()
rng = random.Random(12182026)
start = date(2026, 4, 1)
end = start + timedelta(days=119)
day = lambda i: str(start + timedelta(days=i))


def rnd(x):
    return int(D(str(x)).quantize(D(1), rounding=ROUND_HALF_UP))


def money(n):
    return f"{n/100:.2f}"


def write(p, cols, rows):
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cols.split())
        w.writerows(rows)


def save(p, v):
    p.write_text(json.dumps(v, ensure_ascii=False, indent=2))


events = []
claims = []
lots = []
splits = []
promos = []
rates = []
checks = []
pools = []
db = sqlite3.connect(":memory:")
db.execute("create table ledger(sku,kind,cents integer)")


def post(s, k, n):
    db.execute("insert into ledger values (?,?,?)", (s, k, n))


for market, cur, fx, usd, price in [
    ("US", "USD", 720, 1, 3999),
    ("DE", "EUR", 780, 1.09, 4199),
    ("GB", "GBP", 920, 1.27, 3699),
]:
    # fixed, synthetic USD reporting rate; separate acquisition FX per lot
    rates.append([cur, usd])
    shares = [[], [], []]
    for i in range(120):
        spend = rng.randint(3000, 7000) * (2 if 86 <= i <= 92 else 1)
        a = spend * 40 // 100
        b = spend * 35 // 100
        pool = [a, b, spend - a - b]
        pools.append([market, day(i), cur, spend, *pool])
        for k, n in enumerate(pool):
            shares[k].append(n)
    for k in range(3):
        sku = market + "-ABC"[0] + "ABC"[k]
        src = root / sku
        src.mkdir()
        rows = {t: [] for t in rr.FIELDS}
        n = units = late = cross = due = ret = overlap = unique = naive = 0
        batches = []
        for j in range(5):
            rate = fx + [0, -21, 25, -37, 12][j]
            cny = [6400, 7350, 8700, 7900, 9200][j] + k * 650
            landed = rnd(D(cny) * 100 / rate) + [160, 190, 240, 200, 230][j]
            batches.append(landed)
            lots.append([sku, j, 500, cny, rate / 100, cur, landed])
        for i in range(120):
            common = ["demo", market, sku, cur, day(i)]
            promo = 86 <= i <= 92 or i in (29, 59, 89, 119)
            claim = [0, 0]
            for _ in range(
                rng.randint(5, 11)
                + (10 if promo else 0)
                + (2 if i % 7 in (3, 4) else 0)
            ):
                n += 1
                oid = f"{sku}-{n}"
                qty = rng.choices([1, 2, 3], [80, 16, 4])[0]
                gross = price * qty
                coupon = 300 if rng.random() < 0.28 else 0
                deal = rnd(gross * 0.15) if promo else 0
                discount = coupon + deal
                if discount:
                    promos.append([oid, coupon, deal])
                tax = rnd((gross - discount) * (0.0 if market == "US" else 0.16))
                net = gross - discount - tax
                fee = rnd((gross - discount) * 0.14)
                svc = 50 if coupon else 0
                refund = 0
                if rng.random() < [0.04, 0.115, 0.18][k]:
                    lag = rng.randint(4, 54)
                    refund = rnd(net * rng.choice([0.5, 1, 1]))
                    events.append([oid, day(i), day(i + lag), cur, refund])
                    if day(i)[:7] != day(i + lag)[:7]:
                        cross += 1
                    if i + lag >= 120:
                        late += refund
                    ret += 1
                payout = net - refund - fee - svc
                cogs = 0
                for u in range(qty):
                    j = units // 500
                    units += 1
                    cogs += batches[j]
                    splits.append([oid, j, batches[j]])
                ship = 420 + 175 * (qty - 1)
                for typ, amt in [
                    ("gross_revenue", gross),
                    ("discount", -discount),
                    ("tax", -tax),
                    ("refund", -refund),
                    ("platform_fee", -fee),
                    ("service_cost", -svc),
                    ("cogs", -cogs),
                    ("fulfillment", -ship),
                ]:
                    post(sku, typ, amt)
                rows["orders"].append(
                    common
                    + [oid, qty, money(gross), money(discount), money(tax), "mature"]
                )
                rows["settlement"].append(
                    common
                    + [oid, money(refund), 0, money(fee), money(svc), money(payout)]
                )
                rows["costs"].append(common + [oid, money(cogs), money(ship)])
                touched = []
                for ch, prob in enumerate([0.56, 0.35]):
                    if rng.random() < prob:
                        delay = rng.randint(0, 13)
                        touched.append(ch)
                        claims.append(
                            [oid, day(i), ch, delay, 7 if ch == 0 else 14, net]
                        )
                        if delay < 14:
                            claim[ch] += net
                if touched:
                    unique += net
                if len(touched) == 2:
                    overlap += 1
            for ch, spend in enumerate(
                [rng.randint(4000, 8000) + k * 2300, shares[k][i]]
            ):
                rows["ads"].append(
                    common
                    + [
                        "P1",
                        ["direct", "shared"][ch],
                        "14d",
                        money(spend),
                        money(claim[ch]),
                    ]
                )
                naive += claim[ch]
                post(sku, "ad_spend", -spend)
        for t, records in rows.items():
            rng.shuffle(records)
            write(src / (t + ".csv"), rr.COMMON + " " + rr.FIELDS[t], records)
        amounts = dict(
            db.execute(
                "select kind,sum(cents) from ledger where sku=? group by kind", (sku,)
            )
        )
        expected = sum(amounts.values())
        payout = sum(
            v
            for key, v in amounts.items()
            if key not in ("cogs", "fulfillment", "ad_spend")
        )
        controls = {
            key: abs(amounts[key]) / 100
            for key in ("gross_revenue", "refund", "cogs", "fulfillment", "ad_spend")
        }
        controls["payout"] = payout / 100
        meta = json.loads((rr.ROOT / "examples/reconciliation/meta.json").read_text())
        meta.update(
            case_id="SYNTHETIC-" + sku,
            object_id=sku,
            sku=sku,
            marketplace=market,
            country=market,
            currency=cur,
            start=day(0),
            end=day(119),
            source_ref="synthetic:stress",
            rows={t: len(v) for t, v in rows.items()},
            controls=controls,
        )
        save(src / "meta.json", meta)
        stock = json.loads(
            (rr.ROOT / "examples/starter/replenishment.json").read_text()
        )
        stock.update(
            {key: v for key, v in meta.items() if key in stock and key != "data"}
        )
        stock.update(account="demo", marketplace=market)
        opening = [260, 110, 90][k]
        eta = [12, 19, 12][k]
        stock["data"].update(
            order_date="2026-10-20",
            opening_available=opening,
            current_inventory_position=opening,
            expected_protection_demand=132,
            target_demand_quantile=160,
            target_inventory_position=360,
            cash_capacity_units=300,
            warehouse_capacity_units=300,
            supplier_capacity=300,
            lifecycle_cap=300,
            shelf_life_cap=300,
            timeline=[
                dict(
                    period="D" + str(x),
                    eligible_arrival=360 - opening if x == eta else 0,
                    demand=12,
                    reservation=20 if x == 3 and k else 0,
                    expected_loss=10 if x == 5 and k == 2 else 0,
                    protection_floor=28,
                )
                for x in range(1, 22)
            ],
        )
        save(src / "replenishment.json", stock)
for name, cols, data in [
    ("refunds", "order_id order_date posted currency refund", events),
    (
        "claims",
        "order_id conversion_date channel lag_days original_window net_claim",
        claims,
    ),
    ("lots", "sku lot units cny_cents cny_per_local currency landed_unit", lots),
    ("fifo", "order_id lot unit_cost", splits),
    ("promos", "order_id coupon deal", promos),
    ("fx", "currency usd_per_local", rates),
    ("pool", "market date currency spend A B C", pools),
]:
    write(root / (name + ".csv"), cols, data)
if len(sys.argv) > 2:
    original = Path(sys.argv[2])
    for file in root.rglob("*"):
        if file.is_file():
            if file.read_bytes() != (original / file.relative_to(root)).read_bytes():
                raise ValueError("source drift " + file.name)
    root = original
adapt(root, out / "inputs")
report = portfolio(out / "inputs", out / "results")
for item in report["items"]:
    expected = db.execute(
        "select sum(cents) from ledger where sku=?", (item["sku"],)
    ).fetchone()[0]
    if rnd(D(item["profit"]) * 100) != expected:
        raise ValueError(item["sku"])
if report["total_usd_minor"] != 1433536:
    raise ValueError("portfolio total")
evidence = json.loads((out / "inputs/DE-B/evidence.json").read_text())
# Mutations on a thin-margin DE product. All tests work on copies.
src = root / "DE-B"
meta = json.loads((src / "meta.json").read_text())
stock = json.loads((src / "replenishment.json").read_text())
base = {t: (src / (t + ".csv")).read_bytes() for t in rr.FIELDS}


def attempt(tag, t=None, edit=None, adjust=None, stockedit=None):
    m = copy.deepcopy(meta)
    raw = base.copy()
    s = copy.deepcopy(stock)
    if t:
        lines = list(csv.DictReader(base[t].decode("utf-8-sig").splitlines()))
        edit(lines)
        import io

        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=lines[0])
        w.writeheader()
        w.writerows(lines)
        raw[t] = buf.getvalue().encode()
    if adjust:
        adjust(m)
    try:
        if stockedit:
            stockedit(s["data"])
            r = run("replenishment", s)
            if r["status"] != "proposed":
                raise ValueError(r["error"][-120:])
            result = r["signal"]
            detail = r["conclusion"]
            if tag == "nonaligned MOQ":
                result = "feasible"
                detail = r["metrics"]["final_order_qty"]
                if detail != 30:
                    raise AssertionError(detail)
        else:
            checked = rr.reconcile(m, raw, evidence)
            r = rr.calculate(m, checked)
            result = r["signal"]
            detail = r["metrics"]["ad_contribution_profit"]
    except ValueError as e:
        result = "rejected"
        detail = str(e)
    checks.append([tag, result, detail])
    print(*checks[-1])


def first(**changes):
    return lambda rows: rows[0].update(changes)


attempt("mixed currency", "costs", first(currency="USD"))
attempt("wrong attribution window", "ads", first(attribution_window="7d"))
attempt("duplicate ad", "ads", lambda v: v.append(v[0]))
attempt("unknown order", "settlement", first(order_id="missing"))
attempt("wrong payout", "settlement", first(payout="10"))
attempt("missing cost", "costs", first(cogs=""))
attempt("ad window open", adjust=lambda m: m.update(ad_window_closed=False))
attempt("immature order", "orders", first(maturity="immature"))
attempt("inflated claims", "ads", first(attributed_sales="9999999"))
attempt("wrong quantity", "orders", first(quantity="99999"))
attempt(
    "missing sales cutoff", adjust=lambda m: m.update(as_of_time="2026-07-30T01:00:00Z")
)
attempt("currency relabel", "orders", first(currency="GBP"))
late_ids = {v[0] for v in events if v[2] > str(end)}


def omit(rows):
    for v in rows:
        if v["order_id"] in late_ids:
            v["payout"] = str(D(v["payout"]) + D(v["refund"]))
            v["refund"] = "0"


attempt("late refund independently checked", "settlement", omit)
attempt(
    "late refund controls also stale",
    "settlement",
    omit,
    lambda m: m["controls"].update(
        refund=round(m["controls"]["refund"] - 807.49, 2),
        payout=round(m["controls"]["payout"] + 807.49, 2),
    ),
)


def duplicate(rows):
    for r in rows:
        if r["campaign"] == "shared":
            r["ad_spend"] = str(2 * D(r["ad_spend"]))


extra = sum(r[5] for r in pools if r[0] == "DE")
attempt(
    "duplicated shared spend",
    "ads",
    duplicate,
    lambda m: m["controls"].update(
        ad_spend=round(m["controls"]["ad_spend"] + extra / 100, 2)
    ),
)


def swap(rows):
    other = next(r for r in rows if r["cogs"] != rows[0]["cogs"])
    rows[0]["cogs"], other["cogs"] = other["cogs"], rows[0]["cogs"]


attempt("swapped order costs", "costs", swap)
attempt("negative inventory", stockedit=lambda d: d.update(opening_available=-1))
attempt("duplicate period", stockedit=lambda d: d["timeline"][1].update(period="D1"))
attempt("reverse dates", stockedit=lambda d: d["timeline"].reverse())
attempt("missing horizon", stockedit=lambda d: d.update(timeline=d["timeline"][:2]))
attempt(
    "early unverified arrival",
    stockedit=lambda d: d["timeline"][0].update(eligible_arrival=250),
)
attempt("impossible MOQ", stockedit=lambda d: d.update(moq=100, cash_capacity_units=20))
attempt(
    "nonaligned MOQ",
    stockedit=lambda d: d.update(target_inventory_position=121, moq=25, case_pack=10),
)


def saved(t):
    return list(
        csv.DictReader(
            (src / (t + ".csv")).read_text(encoding="utf-8-sig").splitlines()
        )
    )


q = {v["order_id"]: int(v["quantity"]) for v in saved("orders")}


def new_cost(tag, unit):
    def change(lines):
        for v in lines:
            v["cogs"] = money(unit * q[v["order_id"]])

    attempt(
        tag,
        "costs",
        change,
        lambda m: m["controls"].update(cogs=sum(q.values()) * unit / 100),
    )


new_cost("oldest batch only", next(v[-1] for v in lots if v[0] == "DE-B"))
from collections import defaultdict

wrong = defaultdict(int)
for oid, j, c in splits:
    if oid.startswith("DE-B"):
        wrong[oid] += (
            rnd(D([6400, 7350, 8700, 7900, 9200][j] + 650) / D("7.2"))
            + [160, 190, 240, 200, 230][j]
        )
attempt(
    "wrong FX 7.2 instead of lot FX",
    "costs",
    lambda lines: [v.update(cogs=money(wrong[v["order_id"]])) for v in lines],
    lambda m: m["controls"].update(cogs=sum(wrong.values()) / 100),
)
attempt("promo exceeds gross", "orders", first(discount="8888"))
attempt(
    "promo tax reclassification",
    "orders",
    lambda lines: [
        v.update(tax=str(D(v["tax"]) + D(v["discount"])), discount="0") for v in lines
    ],
)
attempt("fractional cartons", stockedit=lambda d: d.update(case_pack=2.5))

from collections import Counter

print(Counter(c[1] for c in checks))

write(out / "checks.csv", "test outcome detail", checks)
if len(checks) != 28:
    raise AssertionError("coverage")
for i, (name, status, detail) in enumerate(checks, 1):
    expect = {
        7: "provisional",
        8: "provisional",
        21: "arrival_unverified",
        23: "feasible",
    }.get(i, "rejected")
    if status != expect:
        raise AssertionError((name, status, detail, expect))
