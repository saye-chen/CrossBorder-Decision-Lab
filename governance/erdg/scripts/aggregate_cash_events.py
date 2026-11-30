#!/usr/bin/env python3
"""Stream-aggregate million-row raw cash events into daily ERDG-compatible buckets."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from calculate_cash_flow import calculate as calculate_cash_flow
from erdg_common import decimal_string, decimal_value, parse_time


def aggregate_stream(
    rows: Iterable[dict[str, Any]],
    *,
    currency: str,
    opening_cash: str = "0",
    deduplicate_ids: bool = True,
) -> dict[str, Any]:
    """Reduce an arbitrarily large stream of cash events in O(unique_days) memory with ID deduplication on by default."""
    if not isinstance(currency, str) or len(currency) != 3 or currency.upper() != currency:
        raise ValueError("currency must be a three-letter uppercase code")

    daily_in: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    daily_out: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    seen_ids: set[str] | None = set() if deduplicate_ids else None
    digest = hashlib.sha256()
    event_count = 0

    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"row[{index}] must be an object")
        entry_id = row.get("entry_id")
        if not isinstance(entry_id, str) or not entry_id:
            raise ValueError(f"row[{index}].entry_id is required")
        if seen_ids is not None:
            if entry_id in seen_ids:
                raise ValueError(f"row[{index}].entry_id duplicate: {entry_id}")
            seen_ids.add(entry_id)
        row_currency = row.get("currency", currency)
        if row_currency != currency:
            raise ValueError(f"row[{index}].currency mismatch: expected {currency}, got {row_currency}")
        when = parse_time(row.get("occurred_at"), f"row[{index}].occurred_at")
        direction = row.get("direction")
        if direction not in {"inflow", "outflow"}:
            raise ValueError(f"row[{index}].direction invalid")
        amount = decimal_value(row.get("amount"), f"row[{index}].amount")
        if amount < 0:
            raise ValueError(f"row[{index}].amount must be non-negative")

        day = when.date().isoformat()
        if direction == "inflow":
            daily_in[day] += amount
        else:
            daily_out[day] += amount
        event_count += 1
        digest.update(f"{entry_id}|{day}|{direction}|{decimal_string(amount)}\n".encode("utf-8"))

    if event_count == 0:
        raise ValueError("input stream must contain at least one cash event")

    bucket_entries: list[dict[str, str]] = []
    for day in sorted(set(daily_in) | set(daily_out)):
        if daily_in[day] > 0:
            bucket_entries.append(
                {
                    "entry_id": f"BUCKET-{day}-IN",
                    "occurred_at": f"{day}T00:00:00Z",
                    "direction": "inflow",
                    "amount": decimal_string(daily_in[day]),
                }
            )
        if daily_out[day] > 0:
            bucket_entries.append(
                {
                    "entry_id": f"BUCKET-{day}-OUT",
                    "occurred_at": f"{day}T00:00:00Z",
                    "direction": "outflow",
                    "amount": decimal_string(daily_out[day]),
                }
            )

    erdg_result = calculate_cash_flow(
        {
            "currency": currency,
            "opening_cash": opening_cash,
            "entries": bucket_entries,
        }
    )
    return {
        **erdg_result,
        "aggregation_mode": "streaming_daily_buckets",
        "raw_event_count": event_count,
        "bucket_entry_count": len(bucket_entries),
        "raw_stream_sha256": digest.hexdigest(),
    }


def _iter_rows(path: Path) -> Iterable[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                yield row
        return
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                yield json.loads(stripped)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="NDJSON or CSV stream of raw cash events")
    parser.add_argument("--currency", required=True, help="3-letter uppercase currency")
    parser.add_argument("--opening-cash", default="0")
    parser.add_argument("--deduplicate-ids", dest="deduplicate_ids", action="store_true", default=True)
    parser.add_argument("--allow-duplicate-ids", dest="deduplicate_ids", action="store_false")
    args = parser.parse_args()
    try:
        result = aggregate_stream(
            _iter_rows(args.input),
            currency=args.currency,
            opening_cash=args.opening_cash,
            deduplicate_ids=args.deduplicate_ids,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
