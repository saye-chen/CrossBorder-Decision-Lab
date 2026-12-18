"""Translate only the seeded 120-day synthetic dataset. Never infer these terms for sellers."""

import csv, json, shutil
from decimal import Decimal as D
from pathlib import Path
from ledger_evidence import check, round_unit
from reconcile_reports import save, FIELDS


def read(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def adapt(root, out):
    out.mkdir(mode=0o700)
    cfg = dict(
        items=[],
        report_currency="USD",
        fx_ref="synthetic:fixed-management-rates",
        usd_per_local={r["currency"]: r["usd_per_local"] for r in read(root, "fx")},
    )
    bysku = {}
    owner = {}
    dates = {}
    for path in sorted(root.glob("??-?/meta.json")):
        src = path.parent
        meta = json.loads(path.read_text())
        check(
            meta["source_class"] == "synthetic_fixture"
            and meta["source_ref"] == "synthetic:stress",
            "fixture only",
        )
        sku = meta["sku"]
        market = meta["marketplace"]
        check(sku == src.name and sku not in bysku, "unexpected SKU")
        folder = out / sku
        folder.mkdir()
        for name in [*FIELDS, "replenishment", "meta"]:
            filename = name + (".csv" if name in FIELDS else ".json")
            shutil.copyfile(src / filename, folder / filename)
        cfg["items"].append(dict(directory=sku, series=sku[-1]))
        ev = bysku[sku] = dict(
            scope=meta,
            version="fixture-v1",
            source_ref="synthetic:120d",
            method="fifo",
            refunds_through="2026-10-19",
            refund_days=54,
            movements=[],
            refunds=[],
            pools=[],
            claims=[],
            price_book={},
        )
        for row in read(src, "orders"):
            oid = row["order_id"]
            check(oid not in owner, "duplicate fixture order")
            owner[oid] = sku
            dates[oid] = row["date"]
            ev["price_book"][oid] = dict(
                unit={"US": 3999, "DE": 4199, "GB": 3699}[market], coupon=0, deal=0
            )
        for row in read(src, "ads"):
            if row["campaign"] == "direct":
                n = int(D(row["ad_spend"]) * 100)
                ev["pools"].append(
                    dict(
                        campaign="direct",
                        pool_id=sku + "-direct",
                        date=row["date"],
                        currency=meta["currency"],
                        spend=n,
                        allocations={sku: n},
                        unallocated=0,
                    )
                )
    for r in read(root, "pool"):
        alloc = {r["market"] + "-" + s: int(r[s]) for s in "ABC"}
        for sku in alloc:
            bysku[sku]["pools"].append(
                dict(
                    campaign="shared",
                    date=r["date"],
                    currency=r["currency"],
                    spend=int(r["spend"]),
                    allocations=alloc,
                    unallocated=0,
                )
            )
    for r in read(root, "lots"):
        sku = r["sku"]
        j = int(r["lot"])
        bysku[sku]["movements"].append(
            dict(
                kind="receipt",
                date="2026-04-01",
                lot=r["lot"],
                units=int(r["units"]),
                currency=r["currency"],
                source_currency="CNY",
                fx_ref="fixture-lot-" + sku + "-" + str(j),
                source_per_local=r["cny_per_local"],
                freight_minor=[160, 190, 240, 200, 230][j],
                source_minor=int(r["cny_cents"]),
                landed_minor=int(r["landed_unit"]),
            )
        )
    for r in read(root, "fifo"):
        oid = r["order_id"]
        bysku[owner[oid]]["movements"].append(
            dict(
                kind="issue",
                date=dates[oid],
                order_id=oid,
                lot=r["lot"],
                units=1,
                issued_minor=int(r["unit_cost"]),
            )
        )
    for r in read(root, "promos"):
        oid = r["order_id"]
        bysku[owner[oid]]["price_book"][oid].update(
            coupon=int(r["coupon"]), deal=int(r["deal"])
        )
    for sku, ev in bysku.items():
        for row in read(root / sku, "orders"):
            price = ev["price_book"][row["order_id"]]
            base = (
                price["unit"] * int(row["quantity"]) - price["coupon"] - price["deal"]
            )
            price["tax"] = 0 if sku.startswith("US") else round_unit(D(base) * D(".16"))
    for i, r in enumerate(read(root, "refunds")):
        bysku[owner[r["order_id"]]]["refunds"].append(
            dict(**r, id=str(i), minor=int(r["refund"]))
        )
    for r in read(root, "claims"):
        bysku[owner[r["order_id"]]]["claims"].append(
            dict(
                order_id=r["order_id"],
                date=r["conversion_date"],
                campaign=["direct", "shared"][int(r["channel"])],
                lag=int(r["lag_days"]),
                original_window=int(r["original_window"]),
                minor=int(r["net_claim"]),
            )
        )
    for sku, ev in bysku.items():
        ev["fx_book"] = {
            e["fx_ref"]: dict(
                source_currency=e["source_currency"],
                currency=e["currency"],
                source_per_local=e["source_per_local"],
                effective=e["date"],
                expires=e["date"],
                source_ref="synthetic:lots",
            )
            for e in ev["movements"]
            if e["kind"] == "receipt"
        }
        save(out / sku / "evidence.json", ev)
    save(out / "portfolio.json", cfg)
