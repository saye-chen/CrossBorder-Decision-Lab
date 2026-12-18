"""Single-account portfolio. Recompute from source files and reconcile across SKUs."""

import argparse, json
from pathlib import Path
from decimal import Decimal as D
from collections import Counter
import reconcile_reports as rr
from ledger_evidence import check, positive_rate, round_unit


def portfolio(folder, target):
    cfg = json.loads((folder / "portfolio.json").read_text())
    check(
        cfg["fx_ref"] and cfg["report_currency"] == "USD",
        "USD reporting reference required",
    )
    groups = {}
    consumed = {}
    totals = Counter()
    series = Counter()
    rows = []
    scopes = set()
    check(
        target.resolve() != folder.resolve()
        and folder.resolve() not in target.resolve().parents
        and rr.ROOT not in target.resolve().parents,
        "external output only",
    )
    target.mkdir(mode=0o700, parents=True)
    for item in cfg["items"]:
        name = item["directory"]
        check(
            Path(name).name == name and name not in ("", ".", ".."), "invalid directory"
        )
        src = folder / name
        meta = json.loads((src / "meta.json").read_text())
        evidence = json.loads((src / "evidence.json").read_text())
        sku = meta["sku"]
        market = meta["marketplace"]
        currency = meta["currency"]
        scopes.add(
            tuple(
                meta.get(k)
                for k in (
                    "tenant_id",
                    "account",
                    "platform",
                    "start",
                    "end",
                    "as_of_time",
                    "source_class",
                )
            )
        )
        check(len(scopes) == 1, "incompatible portfolio scope")
        check((market, sku) not in consumed, "duplicate portfolio item")
        consumed[market, sku] = True
        rate = positive_rate(cfg["usd_per_local"][currency])
        check(currency != "USD" or rate == 1, "USD identity conversion")
        for pool in evidence["pools"]:
            key = (
                market,
                meta["profile"],
                pool.get("pool_id", pool["campaign"]),
                pool["date"],
            )
            prior, seen, expected = groups.setdefault(
                key, (rr.digest(pool), set(), set(pool["allocations"]))
            )
            check(
                pool["unallocated"] == 0,
                "unallocated spend must be resolved before consolidation",
            )
            check(prior == rr.digest(pool), "inconsistent campaign allocation")
            seen.add(sku)
        r = rr.pipeline(src, target / name, evidence=evidence)
        profit = D(str(r["metrics"]["ad_contribution_profit"]))
        usd = round_unit(profit * rate * 100)
        totals[market] += usd
        series[item["series"]] += usd
        rows.append(
            dict(
                market=market,
                sku=sku,
                series=item["series"],
                currency=currency,
                profit=str(profit),
                usd_minor=usd,
                signal=r["signal"],
                trace=r["trace"],
                checkpoint=r["checkpoint_hash"],
            )
        )
    check(bool(rows), "empty portfolio")
    for _, seen, expected in groups.values():
        check(seen == expected, "incomplete allocation coverage")
    total = sum(totals.values())
    report = dict(
        status=(
            "provisional"
            if any(row["signal"] == "provisional" for row in rows)
            else "proposed"
        ),
        production_ready=False,
        external_write=False,
        scope=list(scopes.pop()),
        manifest=rr.digest(cfg),
        fx_ref=cfg["fx_ref"],
        rates=cfg["usd_per_local"],
        items=rows,
        market_usd_minor=dict(totals),
        series_usd_minor=dict(series),
        total_usd_minor=total,
    )
    report["inventory_review"] = [
        row["sku"] for row in rows if "scale_review_blocked" in row["trace"]
    ]
    lines = [
        "# 组合贡献复核",
        "",
        f"来源 {meta['source_class']} · {meta['start']} 至 {meta['end']} · {report['status']}",
        "",
        f"广告后贡献合计 {total/100:,.2f} USD（非净利润）",
        "",
        "待复核库存的商品：" + "、".join(report["inventory_review"]),
        "",
        "按商品折算到美分再合计。负贡献不直接构成退出建议，归因金额不能当作增量收益。",
    ]
    for heading, group in [("市场", totals), ("系列", series)]:
        lines.extend(["", f"## {heading}", ""])
        lines.extend(
            f"- {key}  {value/100:,.2f} USD" for key, value in sorted(group.items())
        )
    rr.save(target / "portfolio.md", "\n".join(lines))
    rr.save(target / "portfolio-result.json", report)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("target", type=Path)
    args = p.parse_args()
    try:
        print(portfolio(args.folder, args.target)["total_usd_minor"])
    except (ValueError, KeyError, OSError, TypeError) as exc:
        p.error(str(exc))
