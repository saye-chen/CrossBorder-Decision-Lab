#!/usr/bin/env python3
"""Tests for cross-border tax stack, refund fee retention, FX reserve cash bridge, and tiered inventory fees."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PPFC_SCRIPTS = Path(__file__).resolve().parent
ERDG_SCRIPTS = ROOT / "governance/erdg/scripts"
sys.path.insert(0, str(PPFC_SCRIPTS))
sys.path.insert(0, str(ERDG_SCRIPTS))

import aggregate_cash_events as erdg_stream  # noqa: E402
import calculate_fx_cash_bridge as fx_bridge  # noqa: E402
import calculate_pricing_economics as economics  # noqa: E402
from ppfc_common import PPFCError  # noqa: E402


def _base_payload() -> dict:
    return {
        "currency": "EUR",
        "price": "100",
        "quantity": "10",
        "discount_rate": "0",
        "pass_through_tax_rate": "0",
        "refund_rate": "0.1",
        "other_reversals": "0",
        "product_cogs": "25",
        "fulfillment_cost": "8",
        "expected_return_cost": "1",
        "ad_spend": "50",
        "fees": [],
    }


class CrossBorderTaxFxAndTieredFeesTests(unittest.TestCase):
    def test_eu_tax_stack_import_duty_input_vat_and_refund_fee_retention(self):
        payload = _base_payload()
        payload["shipping_revenue_per_unit"] = "5"
        payload["tax_stack"] = {
            "import_duty_rate": "0.10",
            "customs_valuation_per_unit": "30",
            "marketplace_facilitator_tax_rate": "0",
            "seller_remitted_vat_rate": "0.19",
            "input_vat_credit_per_unit": "5",
            "tax_refund_recovery_rate": "1",
        }
        payload["fees"] = [
            {
                "fee_id": "referral",
                "type": "rate",
                "basis": "tax_inclusive_buyer_pay",
                "rate": "0.15",
                "refund_fee_retention_rate": "0.20",
                "refund_fee_retention_cap": "5",
            }
        ]
        result = economics.calculate_scenario(payload)
        self.assertEqual(result["tax_stack_bridge"]["import_duty_cost"], "30")
        self.assertEqual(result["tax_stack_bridge"]["input_vat_credit_applied"], "50")
        # Buyer pay = (100+5)*10 = 1050; raw referral = 157.5
        # Non-refunded = 157.5*0.9 = 141.75; retained = min(157.5*0.1*0.2=3.15, 5*10*0.1=5) = 3.15
        self.assertEqual(result["fees"]["referral"], "144.9")

    def test_vat_full_refund_zero_mf_tax_passthrough_and_shipping_subsidy_bridge(self):
        # 1) 100 EUR with 20% seller-remitted VAT and 100% refund -> net revenue MUST be 0 (not 20).
        full_refund_vat = {
            "currency": "EUR",
            "price": "100",
            "quantity": "1",
            "discount_rate": "0",
            "pass_through_tax_rate": "0",
            "refund_rate": "1",
            "other_reversals": "0",
            "product_cogs": "25",
            "fulfillment_cost": "8",
            "expected_return_cost": "0",
            "ad_spend": "0",
            "fees": [],
            "tax_stack": {
                "seller_remitted_vat_rate": "0.20",
                "tax_refund_recovery_rate": "1",
            },
        }
        r_refund = economics.calculate_scenario(full_refund_vat)
        self.assertEqual(r_refund["revenue_bridge"]["recognized_net_revenue"], "0")

        # 2) 1000 USD with 8% marketplace facilitator tax collected by marketplace on top -> net revenue is 1000.
        mf_tax_case = {
            "currency": "USD",
            "price": "1000",
            "quantity": "1",
            "discount_rate": "0",
            "pass_through_tax_rate": "0",
            "refund_rate": "0",
            "other_reversals": "0",
            "product_cogs": "250",
            "fulfillment_cost": "20",
            "expected_return_cost": "0",
            "ad_spend": "0",
            "fees": [],
            "tax_stack": {"marketplace_facilitator_tax_rate": "0.08"},
        }
        r_mf = economics.calculate_scenario(mf_tax_case)
        self.assertEqual(r_mf["revenue_bridge"]["recognized_net_revenue"], "1000")
        self.assertEqual(r_mf["tax_stack_bridge"]["mf_tax_gross"], "80")

        # 3) Shipping revenue (50) and platform subsidy (10) appear in revenue_bridge and reconcile to recognized_net_revenue.
        ship_sub = {
            **_base_payload(),
            "price": "100",
            "quantity": "1",
            "refund_rate": "0.2",
            "shipping_revenue_per_unit": "50",
            "platform_subsidy_per_unit": "10",
            "product_cogs": "20",
            "fulfillment_cost": "5",
            "expected_return_cost": "0",
            "ad_spend": "0",
        }
        r_ss = economics.calculate_scenario(ship_sub)
        rb = r_ss["revenue_bridge"]
        self.assertEqual(rb["shipping_revenue"], "50")
        self.assertEqual(rb["platform_subsidy"], "10")
        self.assertEqual(rb["gross_revenue"], "160")
        # 160 * (1 - 0.2) = 128
        self.assertEqual(rb["recognized_net_revenue"], "128")

    def test_tax_stack_blocks_nonzero_legacy_pass_through_rate(self):
        payload = _base_payload()
        payload["pass_through_tax_rate"] = "0.1"
        payload["tax_stack"] = {"marketplace_facilitator_tax_rate": "0.08"}
        with self.assertRaises(PPFCError):
            economics.calculate_scenario(payload)

    def test_nonlinear_inventory_low_dos_and_high_return_penalties(self):
        base = _base_payload()
        base["fees"] = [{"fee_id": "ref", "type": "rate", "basis": "item_plus_shipping", "rate": "0.15"}]
        healthy = {
            **base,
            "inventory_fee_schedule": {
                "days_of_supply": "45",
                "low_inventory_tiers": [{"max_days_inclusive": "14", "fee_per_unit": "0.89"}],
                "aged_storage_tiers": [{"min_days_inclusive": "180", "fee_per_unit": "1.50"}],
                "high_return_threshold_rate": "0.05",
                "return_processing_fee_per_unit": "2.00",
            },
        }
        low_dos = {**healthy, "inventory_fee_schedule": {**healthy["inventory_fee_schedule"], "days_of_supply": "10"}}
        aged = {**healthy, "inventory_fee_schedule": {**healthy["inventory_fee_schedule"], "days_of_supply": "210"}}

        r_healthy = economics.calculate_scenario(healthy)
        r_low = economics.calculate_scenario(low_dos)
        r_aged = economics.calculate_scenario(aged)

        # Excess return rate = 0.10 - 0.05 = 0.05 -> 0.05 * 10 * 2.00 = 1
        self.assertEqual(r_healthy["inventory_fee_bridge"]["high_return_processing_fee"], "1")
        self.assertEqual(r_low["inventory_fee_bridge"]["low_inventory_fee"], "8.9")
        self.assertEqual(r_aged["inventory_fee_bridge"]["aged_storage_fee"], "15")
        self.assertLess(
            float(r_low["profit_bridge"]["operating_profit"]),
            float(r_healthy["profit_bridge"]["operating_profit"]),
        )
        self.assertLess(
            float(r_aged["profit_bridge"]["operating_profit"]),
            float(r_healthy["profit_bridge"]["operating_profit"]),
        )

    def test_fx_cash_bridge_tracks_slippage_spread_and_reserve_lockup(self):
        payload = {
            "reporting_currency": "USD",
            "opening_cash": "100",
            "fx_rates": {
                "CNY": {"transaction_rate": "0.14", "settlement_rate": "0.14", "psp_spread_rate": "0"},
                "EUR": {"transaction_rate": "1.10", "settlement_rate": "1.05", "psp_spread_rate": "0.01"},
            },
            "reserve_policy": {"reserve_rate": "0.20", "hold_days": 14},
            "cash_flows": [
                {
                    "flow_id": "PROC-1",
                    "occurred_at": "2026-07-01T00:00:00Z",
                    "currency": "CNY",
                    "direction": "outflow",
                    "amount": "2000",
                },
                {
                    "flow_id": "SALE-1",
                    "occurred_at": "2026-07-05T00:00:00Z",
                    "settlement_at": "2026-07-07T00:00:00Z",
                    "currency": "EUR",
                    "direction": "inflow",
                    "amount": "500",
                },
            ],
        }
        result = fx_bridge.calculate(payload)
        # Outflow: 2000*0.14 = 280 USD -> cash drops from 100 to -180 => peak_funding_required = 180
        # Inflow: 500 EUR @ 1.05 = 525 gross, minus 1% fee (5.25) = 519.75 net; tx was 550 => slippage = -25
        self.assertEqual(result["peak_funding_required"], "180")
        self.assertEqual(result["fx_slippage"], "-25")
        self.assertEqual(result["fx_conversion_fees"], "5.25")
        # 20% of 519.75 = 103.95 held on July 7, released on July 21
        self.assertEqual(result["peak_reserve_held"], "103.95")
        self.assertEqual(result["ending_reserve_held"], "0")
        self.assertEqual(result["ending_cash"], "339.75")

    def test_streaming_erdg_cash_aggregator_handles_above_100k_events(self):
        # 120,000 raw events exceeds single-shot MAX_CASH_EVENTS (100,000),
        # yet reduces cleanly into daily ERDG buckets in O(days) memory.
        def raw_events():
            for i in range(120000):
                day = ((i // 2) % 20) + 1
                yield {
                    "entry_id": f"RAW-{i}",
                    "currency": "USD",
                    "occurred_at": f"2026-07-{day:02d}T12:00:00Z",
                    "direction": "inflow" if i % 2 == 0 else "outflow",
                    "amount": "2.50" if i % 2 == 0 else "1.50",
                }

        result = erdg_stream.aggregate_stream(raw_events(), currency="USD", opening_cash="0")
        self.assertEqual(result["raw_event_count"], 120000)
        self.assertEqual(result["bucket_entry_count"], 40)
        # 60,000 inflows * 2.50 - 60,000 outflows * 1.50 = 60,000
        self.assertEqual(result["ending_cash"], "60000")

    def test_streaming_erdg_deduplicates_entry_ids_by_default_and_fx_records_outflow_fee(self):
        dup_events = [
            {"entry_id": "ORD-1", "currency": "USD", "occurred_at": "2026-07-01T00:00:00Z", "direction": "inflow", "amount": "100"},
            {"entry_id": "ORD-1", "currency": "USD", "occurred_at": "2026-07-01T00:00:00Z", "direction": "inflow", "amount": "100"},
        ]
        with self.assertRaises(ValueError):
            erdg_stream.aggregate_stream(dup_events, currency="USD", opening_cash="0")

        outflow_fx = fx_bridge.calculate(
            {
                "reporting_currency": "USD",
                "opening_cash": "500",
                "fx_rates": {"EUR": {"transaction_rate": "1.10", "settlement_rate": "1.10", "psp_spread_rate": "0.02"}},
                "cash_flows": [
                    {"flow_id": "SUP-1", "occurred_at": "2026-07-01T00:00:00Z", "currency": "EUR", "direction": "outflow", "amount": "100"}
                ],
            }
        )
        # 100 EUR @ 1.10 = 110 gross; 2% outflow conversion fee = 2.2 visible in fx_conversion_fees; fx_slippage = 0.
        self.assertEqual(outflow_fx["fx_conversion_fees"], "2.2")
        self.assertEqual(outflow_fx["fx_slippage"], "0")
        self.assertEqual(outflow_fx["ending_cash"], "387.8")


if __name__ == "__main__":
    unittest.main()
