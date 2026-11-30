#!/usr/bin/env python3
"""Deterministic multi-currency FX slippage, PSP spread, and reserve cash-flow bridge."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from ppfc_common import PPFCError, dec, exact, parse_time, rate


def _convert_amount(
    amount: Decimal,
    currency: str,
    reporting_currency: str,
    fx_rates: dict[str, Any],
    *,
    is_inflow: bool,
) -> tuple[Decimal, Decimal, Decimal]:
    """Return (tx_reporting_amount, settled_reporting_amount, conversion_fee) in reporting currency."""
    if currency == reporting_currency:
        return amount, amount, Decimal("0")
    pair = fx_rates.get(currency)
    if not isinstance(pair, dict):
        raise PPFCError(f"missing FX rate entry for currency {currency}")
    tx_rate = dec(pair.get("transaction_rate"), f"fx_rates.{currency}.transaction_rate", nonnegative=True)
    settle_rate = dec(
        pair.get("settlement_rate", pair.get("transaction_rate")),
        f"fx_rates.{currency}.settlement_rate",
        nonnegative=True,
    )
    if tx_rate <= 0 or settle_rate <= 0:
        raise PPFCError(f"fx_rates.{currency} rates must be positive")
    spread_rate = rate(pair.get("psp_spread_rate", "0"), f"fx_rates.{currency}.psp_spread_rate")
    tx_rep = amount * tx_rate
    settled_gross = amount * settle_rate
    conversion_fee = settled_gross * spread_rate
    settled_net = settled_gross - conversion_fee if is_inflow else settled_gross + conversion_fee
    return tx_rep, settled_net, conversion_fee


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    """Compute multi-currency cash timeline with FX slippage, conversion spread, and rolling reserves."""
    reporting_currency = payload.get("reporting_currency")
    if not isinstance(reporting_currency, str) or len(reporting_currency) != 3 or reporting_currency.upper() != reporting_currency:
        raise PPFCError("reporting_currency must be a 3-letter uppercase code")

    opening_cash = dec(payload.get("opening_cash", "0"), "opening_cash")
    fx_rates = payload.get("fx_rates", {})
    if not isinstance(fx_rates, dict):
        raise PPFCError("fx_rates must be an object")

    reserve_policy = payload.get("reserve_policy") or {}
    reserve_rate = rate(reserve_policy.get("reserve_rate", "0"), "reserve_policy.reserve_rate")
    hold_days = int(reserve_policy.get("hold_days", 0))
    if hold_days < 0:
        raise PPFCError("reserve_policy.hold_days must be non-negative")

    flows = payload.get("cash_flows")
    if not isinstance(flows, list) or not flows:
        raise PPFCError("cash_flows must be a non-empty list")

    daily_settled: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    daily_reserve_delta: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    seen_ids: set[str] = set()
    total_tx_in = Decimal("0")
    total_tx_out = Decimal("0")
    total_settled_in = Decimal("0")
    total_settled_out = Decimal("0")
    total_fx_slippage = Decimal("0")
    total_conversion_fees = Decimal("0")

    for index, item in enumerate(flows):
        if not isinstance(item, dict):
            raise PPFCError(f"cash_flows[{index}] must be an object")
        flow_id = item.get("flow_id")
        if not isinstance(flow_id, str) or not flow_id or flow_id in seen_ids:
            raise PPFCError(f"cash_flows[{index}].flow_id must be unique and non-empty")
        seen_ids.add(flow_id)

        currency = item.get("currency")
        if not isinstance(currency, str) or len(currency) != 3 or currency.upper() != currency:
            raise PPFCError(f"cash_flows[{index}].currency must be a 3-letter uppercase code")
        direction = item.get("direction")
        if direction not in {"inflow", "outflow"}:
            raise PPFCError(f"cash_flows[{index}].direction invalid")

        amount = dec(item.get("amount"), f"cash_flows[{index}].amount", nonnegative=True)
        occurred_dt = parse_time(item.get("occurred_at"), f"cash_flows[{index}].occurred_at")
        settled_dt = parse_time(item.get("settlement_at", item.get("occurred_at")), f"cash_flows[{index}].settlement_at")
        if settled_dt < occurred_dt:
            raise PPFCError(f"cash_flows[{index}].settlement_at precedes occurred_at")

        is_inflow = direction == "inflow"
        tx_rep, settled_net, conv_fee = _convert_amount(
            amount, currency, reporting_currency, fx_rates, is_inflow=is_inflow
        )
        total_conversion_fees += conv_fee

        settle_day = settled_dt.date().isoformat()
        if is_inflow:
            total_tx_in += tx_rep
            total_settled_in += settled_net
            # Inflow slippage = settled gross (before fee) minus tx valuation.
            total_fx_slippage += (settled_net + conv_fee) - tx_rep
            held = settled_net * reserve_rate if reserve_rate > 0 and item.get("apply_reserve", True) else Decimal("0")
            immediate = settled_net - held
            daily_settled[settle_day] += immediate
            if held > 0:
                daily_reserve_delta[settle_day] += held
                release_day = (settled_dt + timedelta(days=hold_days)).date().isoformat()
                daily_settled[release_day] += held
                daily_reserve_delta[release_day] -= held
        else:
            total_tx_out += tx_rep
            total_settled_out += settled_net
            # Outflow FX slippage: higher settlement cost reduces cash (negative impact).
            total_fx_slippage += tx_rep - (settled_net - conv_fee)
            daily_settled[settle_day] -= settled_net

    all_days = sorted(set(daily_settled) | set(daily_reserve_delta))
    balance = opening_cash
    reserve_balance = Decimal("0")
    min_cash = opening_cash
    peak_reserve = Decimal("0")
    timeline = []
    for day in all_days:
        balance += daily_settled[day]
        reserve_balance += daily_reserve_delta[day]
        min_cash = min(min_cash, balance)
        peak_reserve = max(peak_reserve, reserve_balance)
        timeline.append(
            {
                "date": day,
                "net_cash": exact(daily_settled[day]),
                "closing_cash": exact(balance),
                "reserve_held": exact(reserve_balance),
            }
        )

    return {
        "status": "calculated",
        "reporting_currency": reporting_currency,
        "flow_count": len(flows),
        "opening_cash": exact(opening_cash),
        "ending_cash": exact(balance),
        "minimum_cash": exact(min_cash),
        "peak_funding_required": exact(max(Decimal("0"), -min_cash)),
        "peak_reserve_held": exact(peak_reserve),
        "ending_reserve_held": exact(reserve_balance),
        "transaction_inflows": exact(total_tx_in),
        "transaction_outflows": exact(total_tx_out),
        "settled_inflows": exact(total_settled_in),
        "settled_outflows": exact(total_settled_out),
        "fx_slippage": exact(total_fx_slippage),
        "fx_conversion_fees": exact(total_conversion_fees),
        "timeline": timeline,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        print(json.dumps(calculate(payload), ensure_ascii=False, indent=2))
    except (OSError, json.JSONDecodeError, PPFCError, ValueError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
