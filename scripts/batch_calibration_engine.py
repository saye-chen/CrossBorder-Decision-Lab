#!/usr/bin/env python3
"""High-throughput streaming batch aggregation kernel for million-row cross-border calibration."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable


def _dec(value: Any, field: str, default: str | None = None) -> Decimal:
    raw = default if value in (None, "") and default is not None else value
    if raw in (None, ""):
        raise ValueError(f"missing numeric field: {field}")
    try:
        num = Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValueError(f"invalid decimal {field}: {value!r}") from exc
    if not num.is_finite():
        raise ValueError(f"non-finite {field}")
    return num


def _exact(val: Decimal) -> str:
    if val == 0:
        return "0"
    txt = format(val.normalize(), "f")
    return txt.rstrip("0").rstrip(".") if "." in txt else txt


def aggregate_records(
    rows: Iterable[dict[str, Any]],
    *,
    group_by: tuple[str, ...] = ("platform", "country", "parent_asin"),
) -> dict[str, Any]:
    """Stream-aggregate arbitrarily large order/ad streams in O(unique_groups) memory."""
    buckets: dict[tuple[str, ...], dict[str, Any]] = {}
    digest = hashlib.sha256()
    row_count = 0

    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"row[{idx}] must be an object")
        key = tuple(str(row.get(col) or "UNKNOWN") for col in group_by)
        currency = str(row.get("currency") or "USD").upper()
        bucket_key = (*key, currency)
        bucket = buckets.get(bucket_key)
        if bucket is None:
            bucket = {
                "group": dict(zip(group_by, key)),
                "currency": currency,
                "orders": 0,
                "mature_orders": 0,
                "immature_orders": 0,
                "units": Decimal("0"),
                "gross_revenue": Decimal("0"),
                "discounts": Decimal("0"),
                "refunds": Decimal("0"),
                "tax": Decimal("0"),
                "cogs": Decimal("0"),
                "fulfillment": Decimal("0"),
                "platform_fee": Decimal("0"),
                "ad_spend": Decimal("0"),
                "fx_slippage": Decimal("0"),
            }
            buckets[bucket_key] = bucket

        maturity = str(row.get("maturity", "mature")).lower()
        if maturity == "excluded":
            continue
        units = _dec(row.get("units", "1"), "units", "1")
        gross = _dec(row.get("gross_revenue"), "gross_revenue")
        discount = _dec(row.get("discount", "0"), "discount", "0")
        refund = _dec(row.get("refund", "0"), "refund", "0")
        tax = _dec(row.get("tax", "0"), "tax", "0")
        cogs = _dec(row.get("cogs", "0"), "cogs", "0")
        fulfillment = _dec(row.get("fulfillment", "0"), "fulfillment", "0")
        platform_fee = _dec(row.get("platform_fee", "0"), "platform_fee", "0")
        ad_spend = _dec(row.get("ad_spend", "0"), "ad_spend", "0")
        fx_slippage = _dec(row.get("fx_slippage", "0"), "fx_slippage", "0")

        bucket["orders"] += 1
        if maturity == "mature":
            bucket["mature_orders"] += 1
        else:
            bucket["immature_orders"] += 1
        bucket["units"] += units
        bucket["gross_revenue"] += gross
        bucket["discounts"] += discount
        bucket["refunds"] += refund
        bucket["tax"] += tax
        bucket["cogs"] += cogs
        bucket["fulfillment"] += fulfillment
        bucket["platform_fee"] += platform_fee
        bucket["ad_spend"] += ad_spend
        bucket["fx_slippage"] += fx_slippage

        row_count += 1
        digest.update(f"{idx}|{bucket_key}|{_exact(gross)}|{_exact(ad_spend)}\n".encode("utf-8"))

    summaries = []
    for bucket_key in sorted(buckets):
        b = buckets[bucket_key]
        net_rev = b["gross_revenue"] - b["discounts"] - b["refunds"] - b["tax"]
        pre_ad = net_rev - b["cogs"] - b["fulfillment"] - b["platform_fee"] + b["fx_slippage"]
        post_ad = pre_ad - b["ad_spend"]
        summaries.append(
            {
                **b["group"],
                "currency": b["currency"],
                "orders": b["orders"],
                "mature_orders": b["mature_orders"],
                "immature_orders": b["immature_orders"],
                "maturity_status": "mature" if b["immature_orders"] == 0 else "provisional",
                "units": _exact(b["units"]),
                "gross_revenue": _exact(b["gross_revenue"]),
                "net_revenue": _exact(net_rev),
                "pre_ad_contribution": _exact(pre_ad),
                "post_ad_contribution": _exact(post_ad),
                "ad_spend": _exact(b["ad_spend"]),
                "fx_slippage": _exact(b["fx_slippage"]),
                "contribution_margin_rate": _exact(post_ad / net_rev) if net_rev > 0 else None,
            }
        )

    return {
        "status": "aggregated",
        "row_count": row_count,
        "group_count": len(summaries),
        "stream_sha256": digest.hexdigest(),
        "groups": summaries,
    }


def _iter_input(path: Path) -> Iterable[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            yield from csv.DictReader(handle)
        return
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                yield json.loads(stripped)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="CSV or NDJSON stream")
    parser.add_argument("--group-by", default="platform,country,parent_asin")
    args = parser.parse_args()
    try:
        cols = tuple(part.strip() for part in args.group_by.split(",") if part.strip())
        if not cols:
            raise ValueError("group-by must specify at least one column")
        result = aggregate_records(_iter_input(args.input), group_by=cols)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
