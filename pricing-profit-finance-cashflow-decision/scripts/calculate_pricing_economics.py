#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

from ppfc_common import PPFCError, dec, exact, rate


BASES = {
    "gross_revenue",
    "tax_exclusive_revenue",
    "recognized_net_revenue",
    "tax_inclusive_buyer_pay",
    "item_plus_shipping",
    "subsidy_adjusted",
}


def fee_amount(
    fee: dict[str, Any],
    bases: dict[str, Decimal],
    index: int,
    refund_rate: Decimal = Decimal("0"),
    quantity: Decimal = Decimal("1"),
) -> Decimal:
    """Calculate deterministic platform/payment fee including optional refund fee retention."""
    basis_name = fee.get("basis")
    if basis_name not in BASES:
        raise PPFCError(f"fees[{index}].basis invalid")
    basis = bases[basis_name]
    kind = fee.get("type")
    fixed = dec(fee.get("fixed", "0"), f"fees[{index}].fixed", nonnegative=True)
    fee_rate = rate(fee.get("rate", "0"), f"fees[{index}].rate")
    if kind == "amount":
        amount = fixed
    elif kind == "rate":
        amount = basis * fee_rate
    elif kind == "fixed_plus_rate":
        amount = fixed + basis * fee_rate
    else:
        raise PPFCError(f"fees[{index}].type invalid")
    minimum = dec(fee.get("minimum", "0"), f"fees[{index}].minimum", nonnegative=True)
    amount = max(amount, minimum)
    if fee.get("maximum") is not None:
        amount = min(amount, dec(fee["maximum"], f"fees[{index}].maximum", nonnegative=True))
    if "refund_fee_retention_rate" in fee and refund_rate > 0 and basis_name != "recognized_net_revenue":
        retention_rate = rate(fee["refund_fee_retention_rate"], f"fees[{index}].refund_fee_retention_rate")
        non_refunded_portion = amount * (Decimal("1") - refund_rate)
        refunded_gross_fee = amount * refund_rate
        retained_fee = refunded_gross_fee * retention_rate
        if fee.get("refund_fee_retention_cap") is not None:
            cap_per_unit = dec(fee["refund_fee_retention_cap"], f"fees[{index}].refund_fee_retention_cap", nonnegative=True)
            retained_fee = min(retained_fee, cap_per_unit * quantity * refund_rate)
        amount = non_refunded_portion + retained_fee
    return amount


def _compute_tax_stack(
    discounted_item_rev: Decimal,
    shipping_rev: Decimal,
    quantity: Decimal,
    refund_rate: Decimal,
    tax_stack: dict[str, Any],
) -> dict[str, Decimal]:
    """Compute cross-border customs duty, marketplace-facilitator tax, and seller-remitted VAT."""
    taxable_order_base = discounted_item_rev + shipping_rev
    mf_rate = rate(tax_stack.get("marketplace_facilitator_tax_rate", "0"), "tax_stack.marketplace_facilitator_tax_rate")
    seller_vat_rate = rate(tax_stack.get("seller_remitted_vat_rate", "0"), "tax_stack.seller_remitted_vat_rate")
    recovery_rate = rate(tax_stack.get("tax_refund_recovery_rate", "1"), "tax_stack.tax_refund_recovery_rate")
    mf_tax_gross = taxable_order_base * mf_rate
    seller_vat_gross = taxable_order_base * seller_vat_rate
    if "import_duty_per_unit" in tax_stack:
        import_duty = dec(tax_stack["import_duty_per_unit"], "tax_stack.import_duty_per_unit", nonnegative=True) * quantity
    else:
        customs_val = dec(tax_stack.get("customs_valuation_per_unit", "0"), "tax_stack.customs_valuation_per_unit", nonnegative=True)
        duty_rate = rate(tax_stack.get("import_duty_rate", "0"), "tax_stack.import_duty_rate")
        import_duty = customs_val * duty_rate * quantity
    input_vat_credit = dec(tax_stack.get("input_vat_credit_per_unit", "0"), "tax_stack.input_vat_credit_per_unit", nonnegative=True) * quantity
    # On refunds, only `recovery_rate` of seller VAT / MF tax is recovered; unrecovered portion stays a cost drag.
    mf_tax_net = mf_tax_gross * (Decimal("1") - refund_rate * recovery_rate)
    seller_vat_before_credit = seller_vat_gross * (Decimal("1") - refund_rate * recovery_rate)
    seller_vat_net_payable = max(Decimal("0"), seller_vat_before_credit - input_vat_credit)
    input_vat_credit_applied = min(seller_vat_before_credit, input_vat_credit)
    return {
        "mf_tax_gross": mf_tax_gross,
        "mf_tax_net": mf_tax_net,
        "seller_vat_gross": seller_vat_gross,
        "seller_vat_before_credit": seller_vat_before_credit,
        "seller_vat_net_payable": seller_vat_net_payable,
        "import_duty_cost": import_duty,
        "input_vat_credit_applied": input_vat_credit_applied,
        # MF tax is collected and remitted by the marketplace on top of seller price, so only seller VAT reduces seller proceeds.
        "total_pass_through_tax": seller_vat_before_credit,
    }


def _compute_inventory_penalties(
    schedule: dict[str, Any],
    quantity: Decimal,
    refund_rate: Decimal,
) -> dict[str, Decimal]:
    """Compute nonlinear low-inventory, aged-storage, and high-return processing fees."""
    dos = dec(schedule["days_of_supply"], "inventory_fee_schedule.days_of_supply", nonnegative=True)
    low_inv_fee = Decimal("0")
    low_tiers = sorted(
        schedule.get("low_inventory_tiers", []),
        key=lambda item: dec(item["max_days_inclusive"], "low_inventory_tier.max_days_inclusive", nonnegative=True),
    )
    for tier in low_tiers:
        if dos <= dec(tier["max_days_inclusive"], "low_inventory_tier.max_days_inclusive", nonnegative=True):
            low_inv_fee = dec(tier["fee_per_unit"], "low_inventory_tier.fee_per_unit", nonnegative=True) * quantity
            break

    aged_fee = Decimal("0")
    aged_tiers = sorted(
        schedule.get("aged_storage_tiers", []),
        key=lambda item: dec(item["min_days_inclusive"], "aged_storage_tier.min_days_inclusive", nonnegative=True),
        reverse=True,
    )
    for tier in aged_tiers:
        if dos >= dec(tier["min_days_inclusive"], "aged_storage_tier.min_days_inclusive", nonnegative=True):
            aged_fee = dec(tier["fee_per_unit"], "aged_storage_tier.fee_per_unit", nonnegative=True) * quantity
            break

    return_proc_fee = Decimal("0")
    threshold = rate(schedule.get("high_return_threshold_rate", "0"), "inventory_fee_schedule.high_return_threshold_rate")
    per_return_fee = dec(schedule.get("return_processing_fee_per_unit", "0"), "inventory_fee_schedule.return_processing_fee_per_unit", nonnegative=True)
    if refund_rate > threshold and per_return_fee > 0:
        mode = schedule.get("return_fee_mode", "excess_over_threshold")
        billable_rate = refund_rate if mode == "full_returned_units" else (refund_rate - threshold)
        return_proc_fee = billable_rate * quantity * per_return_fee

    return {
        "low_inventory_fee": low_inv_fee,
        "aged_storage_fee": aged_fee,
        "high_return_processing_fee": return_proc_fee,
        "total_inventory_penalty_fees": low_inv_fee + aged_fee + return_proc_fee,
    }


def calculate_scenario(payload: dict[str, Any], price_override: Decimal | None = None) -> dict[str, Any]:
    price = price_override if price_override is not None else dec(payload.get("price"), "price", nonnegative=True)
    quantity = dec(payload.get("quantity", "1"), "quantity", nonnegative=True)
    if price <= 0 or quantity <= 0:
        raise PPFCError("price and quantity must be positive")
    gross_item = price * quantity
    shipping_rev = dec(payload.get("shipping_revenue_per_unit", "0"), "shipping_revenue_per_unit", nonnegative=True) * quantity
    platform_subsidy = dec(payload.get("platform_subsidy_per_unit", "0"), "platform_subsidy_per_unit", nonnegative=True) * quantity
    gross = gross_item + shipping_rev + platform_subsidy
    discount = gross_item * rate(payload.get("discount_rate", "0"), "discount_rate")
    refund_rate = rate(payload.get("refund_rate", "0"), "refund_rate")
    pass_through_rate = rate(payload.get("pass_through_tax_rate", "0"), "pass_through_tax_rate")
    other_reversals = dec(payload.get("other_reversals", "0"), "other_reversals", nonnegative=True)

    discounted_item_rev = gross_item - discount
    tax_stack_data = payload.get("tax_stack")
    tax_bridge: dict[str, str] | None = None
    import_duty_cost = Decimal("0")
    input_vat_credit_applied = Decimal("0")
    if tax_stack_data is not None:
        if pass_through_rate != 0:
            raise PPFCError("pass_through_tax_rate must be 0 when tax_stack is provided")
        stack = _compute_tax_stack(discounted_item_rev, shipping_rev, quantity, refund_rate, tax_stack_data)
        tax = stack["total_pass_through_tax"]
        import_duty_cost = stack["import_duty_cost"]
        input_vat_credit_applied = stack["input_vat_credit_applied"]
        tax_exclusive = discounted_item_rev + shipping_rev - stack["seller_vat_gross"]
        # Buyer refund includes gross seller VAT portion; refunded platform subsidy is clawed back proportionally.
        refund = (discounted_item_rev + shipping_rev + platform_subsidy) * refund_rate
        net = gross - discount - tax - refund - other_reversals
        buyer_pay_gross = discounted_item_rev + shipping_rev + stack["mf_tax_gross"]
        tax_bridge = {k: exact(v) for k, v in stack.items()}
    else:
        tax = discounted_item_rev * pass_through_rate
        tax_exclusive = discounted_item_rev + shipping_rev - tax
        refund = (tax_exclusive + platform_subsidy) * refund_rate
        net = gross - discount - tax - refund - other_reversals
        buyer_pay_gross = discounted_item_rev + shipping_rev

    bases = {
        "gross_revenue": gross,
        "tax_exclusive_revenue": tax_exclusive,
        "recognized_net_revenue": net,
        "tax_inclusive_buyer_pay": buyer_pay_gross,
        "item_plus_shipping": discounted_item_rev + shipping_rev,
        "subsidy_adjusted": discounted_item_rev + platform_subsidy,
    }
    fees: dict[str, Decimal] = {}
    seen: set[str] = set()
    for index, fee in enumerate(payload.get("fees", [])):
        fee_id = fee.get("fee_id")
        if not fee_id or fee_id in seen:
            raise PPFCError("fee_id must be non-empty and unique")
        seen.add(fee_id)
        fees[fee_id] = fee_amount(fee, bases, index, refund_rate=refund_rate, quantity=quantity)
    product = dec(payload.get("product_cogs"), "product_cogs", nonnegative=True) * quantity
    fulfillment = dec(payload.get("fulfillment_cost"), "fulfillment_cost", nonnegative=True) * quantity
    expected_returns = dec(payload.get("expected_return_cost", "0"), "expected_return_cost", nonnegative=True) * quantity
    inv_penalty_bridge: dict[str, str] | None = None
    inv_penalty_total = Decimal("0")
    if "inventory_fee_schedule" in payload:
        penalties = _compute_inventory_penalties(payload["inventory_fee_schedule"], quantity, refund_rate)
        inv_penalty_total = penalties["total_inventory_penalty_fees"]
        inv_penalty_bridge = {k: exact(v) for k, v in penalties.items()}
    marketing = dec(payload.get("variable_marketing_cost", "0"), "variable_marketing_cost", nonnegative=True)
    service = dec(payload.get("variable_service_cost", "0"), "variable_service_cost", nonnegative=True)
    avoidable_period = dec(payload.get("avoidable_period_cost", "0"), "avoidable_period_cost", nonnegative=True)
    allocated_operating = dec(payload.get("allocated_operating_expense", "0"), "allocated_operating_expense", nonnegative=True)
    ad_spend = dec(payload.get("ad_spend", "0"), "ad_spend", nonnegative=True)
    platform_payment = sum(fees.values(), Decimal("0"))
    gross_profit = net - product - import_duty_cost + input_vat_credit_applied
    contribution1 = gross_profit - fulfillment - platform_payment - expected_returns - inv_penalty_total
    contribution2 = contribution1 - marketing - service - ad_spend
    contribution3 = contribution2 - avoidable_period
    operating_profit = contribution3 - allocated_operating
    pre_ad = contribution2 + ad_spend
    required_profit = dec(payload.get("required_profit", "0"), "required_profit", nonnegative=True)
    risk_buffer = dec(payload.get("risk_buffer", "0"), "risk_buffer", nonnegative=True)
    allowable_ad = pre_ad - required_profit - risk_buffer
    metrics: dict[str, str | None] = {
        "PROFIT_MARGIN": exact(operating_profit / net) if net > 0 else None,
        "PROFIT_ON_COST": exact(operating_profit / (net - operating_profit)) if net - operating_profit > 0 else None,
        "ACOS_ATTR_NET": exact(ad_spend / net) if net > 0 else None,
        "ROAS_ATTR_NET": exact(net / ad_spend) if ad_spend > 0 else None,
        "BREAK_EVEN_ACOS_NET": exact(pre_ad / net) if net > 0 and pre_ad > 0 else None,
        "BREAK_EVEN_ROAS_NET": exact(net / pre_ad) if pre_ad > 0 else None,
        "TARGET_ROAS_NET": exact(net / allowable_ad) if allowable_ad > 0 else None,
    }
    status = "calculated" if pre_ad > 0 else "BLOCKED_NO_PRE_AD_CONTRIBUTION"
    out: dict[str, Any] = {
        "status": status, "currency": payload.get("currency"), "price": exact(price), "quantity": exact(quantity),
        "revenue_bridge": {
            "gross_item_revenue": exact(gross_item),
            "shipping_revenue": exact(shipping_rev),
            "platform_subsidy": exact(platform_subsidy),
            "gross_revenue": exact(gross), "discounts": exact(discount), "pass_through_tax": exact(tax),
            "refunds": exact(refund), "other_reversals": exact(other_reversals), "recognized_net_revenue": exact(net),
        },
        "fees": {key: exact(value) for key, value in fees.items()},
        "profit_bridge": {
            "gross_profit": exact(gross_profit), "contribution_1": exact(contribution1),
            "contribution_2": exact(contribution2), "contribution_3": exact(contribution3),
            "operating_profit": exact(operating_profit), "pre_ad_contribution": exact(pre_ad),
            "allowable_ad_spend": exact(max(Decimal("0"), allowable_ad)),
        },
        "metrics": metrics,
    }
    if tax_bridge is not None:
        out["tax_stack_bridge"] = tax_bridge
    if inv_penalty_bridge is not None:
        out["inventory_fee_bridge"] = inv_penalty_bridge
    return out


def solve_target(payload: dict[str, Any]) -> dict[str, Any]:
    target = rate(payload.get("target_profit_margin"), "target_profit_margin")
    low = dec(payload.get("search_low"), "search_low", nonnegative=True)
    high = dec(payload.get("search_high"), "search_high", nonnegative=True)
    if low <= 0 or high <= low:
        raise PPFCError("search bounds invalid")
    iterations = int(payload.get("iterations", 100))
    for _ in range(iterations):
        mid = (low + high) / 2
        result = calculate_scenario(payload, mid)
        margin = result["metrics"]["PROFIT_MARGIN"]
        if margin is not None and Decimal(margin) >= target:
            high = mid
        else:
            low = mid
    result = calculate_scenario(payload, high)
    if result["metrics"]["PROFIT_MARGIN"] is None or Decimal(result["metrics"]["PROFIT_MARGIN"]) < target:
        raise PPFCError("target margin not achievable in search bounds")
    result["solved_target_profit_margin"] = exact(target)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_text())
        result = solve_target(payload) if "target_profit_margin" in payload else calculate_scenario(payload)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] == "calculated" else 2
    except (OSError, json.JSONDecodeError, PPFCError, ValueError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
