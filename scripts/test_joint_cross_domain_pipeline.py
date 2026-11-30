#!/usr/bin/env python3
"""End-to-end joint cross-domain integration tests across all upgraded D01-D14 and ERDG kernels."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel_path: str, name: str, extra_sys_path: Path | None = None):
    if extra_sys_path is not None and str(extra_sys_path) not in sys.path:
        sys.path.insert(0, str(extra_sys_path))
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


batch_engine = _load("scripts/batch_calibration_engine.py", "joint_batch_engine")
capm_funnel = _load(
    "creator-affiliate-partnership-management/scripts/reverse_funnel.py",
    "joint_capm_funnel",
    ROOT / "creator-affiliate-partnership-management/scripts",
)
lifd_forecast = _load(
    "logistics-inventory-fulfillment-decision/scripts/demand_forecast.py",
    "joint_lifd_forecast",
    ROOT / "logistics-inventory-fulfillment-decision/scripts",
)
lifd_replenish = _load(
    "logistics-inventory-fulfillment-decision/scripts/replenishment.py",
    "joint_lifd_replenish",
)
lifd_flow = _load(
    "logistics-inventory-fulfillment-decision/scripts/multi_warehouse_flow.py",
    "joint_lifd_flow",
)
ppfc_econ = _load(
    "pricing-profit-finance-cashflow-decision/scripts/calculate_pricing_economics.py",
    "joint_ppfc_econ",
    ROOT / "pricing-profit-finance-cashflow-decision/scripts",
)
ppfc_fx = _load(
    "pricing-profit-finance-cashflow-decision/scripts/calculate_fx_cash_bridge.py",
    "joint_ppfc_fx",
)
ppfc_games = _load(
    "pricing-profit-finance-cashflow-decision/scripts/evaluate_platform_pricing_games.py",
    "joint_ppfc_games",
)
aamo_profit = _load(
    "advertising-analysis-measurement-optimization/scripts/mature_profit.py",
    "joint_aamo_profit",
    ROOT / "advertising-analysis-measurement-optimization/scripts",
)
aamo_media = _load(
    "advertising-analysis-measurement-optimization/scripts/estimate_media_response.py",
    "joint_aamo_media",
)
aamo_econ = _load(
    "advertising-analysis-measurement-optimization/scripts/ad_economics.py",
    "joint_aamo_econ",
)
aamo_alloc = _load(
    "advertising-analysis-measurement-optimization/scripts/allocate_budget.py",
    "joint_aamo_alloc",
)
plco_variant = _load(
    "platform-store-listing-conversion/scripts/evaluate_variant_structure.py",
    "joint_plco_variant",
    ROOT / "platform-store-listing-conversion/scripts",
)
ltma_domains = _load(
    "legal-tax-intellectual-property-market-access-decision/scripts/evaluate_professional_domains.py",
    "joint_ltma_domains",
)
cidm_portfolio = _load(
    "category-investment-decision/scripts/portfolio_selector.py",
    "joint_cidm_portfolio",
)
erdg_cash_stream = _load(
    "governance/erdg/scripts/aggregate_cash_events.py",
    "joint_erdg_cash_stream",
    ROOT / "governance/erdg/scripts",
)
erdg_layers = _load("governance/erdg/scripts/calculate_economic_layers.py", "joint_erdg_layers")
erdg_handoff = _load("governance/erdg/scripts/validate_handoff.py", "joint_erdg_handoff")
erdg_cycle = _load("governance/erdg/scripts/validate_decision_cycle.py", "joint_erdg_cycle")
erdg_contract = _load("governance/erdg/scripts/validate_contract.py", "joint_erdg_contract")
copo = _load(
    "cross-domain-operating-posture-orchestration/scripts/copo.py",
    "joint_copo",
    ROOT / "cross-domain-operating-posture-orchestration/scripts",
)
domain_quality = _load("governance/decision-quality/validate_domain_quality.py", "joint_domain_quality")
report_quality = _load("scripts/evaluate_report_quality.py", "joint_report_quality")


def _sha256(obj: object) -> str:
    return hashlib.sha256(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _signed_receipt(owner: str, decision: str = "accepted") -> dict:
    authority = (
        copo.DOMAIN_BY_ID[owner]["owned_decision_types"][0]
        if owner in copo.DOMAIN_BY_ID
        else {
            "F01": "causal_qualification",
            "F02": "localization_comparability",
            "ERDG": "governance_validation",
        }[owner]
    )
    h = "a" * 64
    gov = {
        "schema_version": "2.0.0",
        "runtime_version": "COPO-2026.07",
        "object_version": "v1",
        "as_of_time": "2026-08-11T00:00:00Z",
        "owner": owner,
        "status": decision,
        "allowed_uses": ["receipt_validation"],
        "forbidden_uses": ["external_write"],
        "input_hash": h,
        "content_hash": h,
        "state_hash": h,
    }
    rec = {
        "receipt_id": f"R-{owner}",
        "request_ref": "Q",
        "cycle_id": "C1",
        "scope_ref": "S1",
        "owner": owner,
        "owner_authority": authority,
        "decision": decision,
        "accepted_fields": [f"A-{owner}"],
        "allowed_uses": ["operating_posture_synthesis", "approved_action_sequencing"],
        "packet_version": 1,
        "expires_at": "2027-01-01T00:00:00Z",
        "governance": gov,
        "external_write": False,
    }
    rec["packet_hash"] = copo.canonical_hash(copo.receipt_signed_payload(rec))
    gov["content_hash"] = rec["packet_hash"]
    return rec


def _make_handoff(
    *,
    msg_id: str,
    src_id: str,
    src_auth: str,
    dst_id: str,
    dst_auth: str,
    phase: str,
    gate_id: str,
    calc_ref: str,
    payload_obj: object,
) -> dict:
    src = copo.DOMAIN_BY_ID[src_id]
    dst = copo.DOMAIN_BY_ID[dst_id]
    digest = _sha256(payload_obj)
    return {
        "message_id": msg_id,
        "message_version": "v2",
        "contract_version": "ERDG-CONTRACT-2026.07",
        "decision_cycle_id": "CYCLE-JOINT-2026-11",
        "packet_type": "constraint",
        "decision_phase": phase,
        "source": {"domain_id": src_id, "skill": src["skill"], "availability": src["availability"]},
        "target": {"domain_id": dst_id, "skill": dst["skill"], "availability": dst["availability"]},
        "decision_question": f"Propagate {src_id} outputs to {dst_id}",
        "object_ref": {"object_id": "PARENT-HERO", "object_version": "v1"},
        "runtime_versions": {
            src["skill"]: f"{src['runtime_prefix']}-2026.07",
            dst["skill"]: f"{dst['runtime_prefix']}-2026.07",
        },
        "authority": {
            "source_authority": src_auth,
            "target_authority": dst_auth,
            "ownership_transfer": False,
            "requested_response": "validate",
        },
        "evidence_refs": [f"E-{src_id}-1"],
        "calculation_refs": [calc_ref],
        "allowed_uses": ["proposed_cross_domain_input"],
        "forbidden_uses": ["override_owner_decision", "automatic_external_write"],
        "participant_status": "contributed",
        "gate_binding": {"gate_id": gate_id, "gate_status": "passed"},
        "impact": {
            "affected_domains": [src_id, dst_id],
            "affected_claims": [f"C-{dst_id}-1"],
            "preserved_results": [f"BASE-{src_id}"],
        },
        "lineage": {"input_hash": digest, "packet_hash": digest},
    }


class JointCrossDomainPipelineTests(unittest.TestCase):
    def test_01_full_end_to_end_pipeline_across_all_upgraded_modules(self):
        # 1) Batch stream aggregation across 5,000 multi-variant, multi-currency-slippage rows
        def raw_orders():
            for i in range(5000):
                is_hero = (i % 5 == 0)
                yield {
                    "order_id": f"ORD-{i:05d}",
                    "platform": "Amazon",
                    "country": "US",
                    "parent_asin": "PARENT-HERO" if i % 2 == 0 else "PARENT-STEADY",
                    "promoted_sku": "SKU-HERO" if (i % 2 == 0) else "SKU-STEADY",
                    "purchased_sku": "SKU-HERO" if is_hero else ("SKU-PROFIT" if i % 2 == 0 else "SKU-STEADY"),
                    "currency": "USD",
                    "maturity": "mature",
                    "units": "1",
                    "gross_revenue": "35" if is_hero else "85",
                    "discount": "0",
                    "refund": "2" if is_hero else "4",
                    "tax": "0",
                    "chargeback": "0",
                    "cogs": "18" if is_hero else "26",
                    "fulfillment": "6",
                    "platform_fee": "5.25" if is_hero else "12.75",
                    "service_cost": "1",
                    "ad_spend": "12" if is_hero else "2",
                    "fx_slippage": "-0.25",
                }

        batch_summary = batch_engine.aggregate_records(raw_orders())
        self.assertEqual(batch_summary["row_count"], 5000)
        parent_hero_batch = next(g for g in batch_summary["groups"] if g["parent_asin"] == "PARENT-HERO")
        self.assertGreater(Decimal(parent_hero_batch["post_ad_contribution"]), Decimal("0"))

        # 2) CAPM creator outreach funnel + sample burn + viral decay pulse -> proposed to LIFD
        capm_res = capm_funnel.calculate(
            {
                "target_deliveries": 20,
                "stages": [
                    {"name": "outreach_replied", "rate": 0.25},
                    {"name": "sample_shipped", "rate": 0.50},
                    {"name": "video_posted", "rate": 0.40},
                ],
                "sample_stage_name": "sample_shipped",
                "unit_sample_landed_cost": 18.0,
                "viral_hit_rate": 0.10,
                "viral_peak_daily_units": 30.0,
                "content_half_life_days": 7.0,
                "horizon_days": 14,
            }
        )
        pulse_daily_lift = capm_res["sample_burn_and_pulse"]["daily_proposed_demand_pulse"][0]
        self.assertEqual(capm_res["sample_burn_and_pulse"]["sample_units_required"], 50)

        # 3) LIFD stockout-censored demand imputation -> joint LT×Demand ROP -> 2-echelon 3PL->FBA routing
        forecast_res = lifd_forecast.run(
            {
                "history": [22, 24, 0, 0, 26, 48, 25],
                "stockout_flags": [False, False, True, True, False, False, False],
                "seasonality_indices": [1.0, 1.0, 1.0, 1.0, 1.0, 2.0, 1.0],
                "future_seasonality_indices": [1.2, 1.0],
                "horizon": 2,
                "window": 4,
            }
        )
        self.assertEqual(forecast_res["imputed_stockout_periods"], 2)
        base_daily_demand = forecast_res["forecast"][0]
        daily_samples = [
            round(base_daily_demand * m + (pulse_daily_lift * 0.2 if m > 1.0 else 0.0), 2)
            for m in (0.7, 0.9, 1.0, 1.2, 1.5)
        ]
        repl_res = lifd_replenish.run(
            {
                "lead_time_samples": [14, 16, 18, 22, 35],
                "daily_demand_samples": daily_samples,
                "target_service_level": 0.95,
                "peak_demand_correlation": 0.6,
                "current_inventory_position": 450,
                "opening_available": 350,
                "case_pack": 20,
                "moq": 200,
                "order_date": "2026-08-11",
                "supplier_confirmation_days": 1,
                "production_days": 7,
                "quality_release_days": 1,
                "origin_handling_days": 2,
                "main_haul_days": 16,
                "customs_days": 2,
                "inbound_days": 3,
                "receiving_putaway_days": 2,
            }
        )
        order_qty = repl_res["final_order_qty"]
        self.assertGreater(order_qty, 0)
        flow_res = lifd_flow.run(
            {
                "warehouses": [{"id": "CN-SZ", "capacity": 5000}],
                "intermediate_hubs": [{"id": "US-3PL-LA", "capacity": 2000, "handling_cost": 0.35}],
                "destinations": [{"id": "FBA-ONT8", "demand": order_qty}],
                "arcs": [
                    {
                        "warehouse": "CN-SZ",
                        "destination": "FBA-ONT8",
                        "capacity": 5000,
                        "unit_cost": 3.0,
                        "placement_fee": 1.4,
                        "compliance_pass": True,
                    }
                ],
                "warehouse_to_hub_arcs": [
                    {"warehouse": "CN-SZ", "hub": "US-3PL-LA", "capacity": 5000, "unit_cost": 1.8, "compliance_pass": True}
                ],
                "hub_to_destination_arcs": [
                    {
                        "hub": "US-3PL-LA",
                        "destination": "FBA-ONT8",
                        "capacity": 5000,
                        "unit_cost": 0.8,
                        "placement_fee": 0.0,
                        "compliance_pass": True,
                    }
                ],
                "container_cube_cbm": 68.0,
                "unit_cube_cbm": 0.05,
            }
        )
        self.assertEqual(flow_res["decision"], "pass")
        unit_freight = Decimal(str(round(flow_res["total_cost"] / order_qty, 4)))
        days_of_supply = Decimal(str(round((350 + order_qty) / max(base_daily_demand, 1.0), 2)))

        # 4) PPFC consumes LIFD unit freight + days_of_supply into tax-stack, FX cash bridge, and platform pricing guards
        ppfc_res = ppfc_econ.calculate_scenario(
            {
                "currency": "USD",
                "price": "85",
                "quantity": str(order_qty),
                "discount_rate": "0.05",
                "pass_through_tax_rate": "0",
                "refund_rate": "0.06",
                "product_cogs": "26",
                "fulfillment_cost": str(Decimal("4.2") + unit_freight),
                "expected_return_cost": "1.5",
                "ad_spend": str(order_qty * 8),
                "tax_stack": {
                    "import_duty_rate": "0.075",
                    "customs_valuation_per_unit": "26",
                    "marketplace_facilitator_tax_rate": "0.08",
                    "seller_remitted_vat_rate": "0",
                    "tax_refund_recovery_rate": "1",
                },
                "inventory_fee_schedule": {
                    "days_of_supply": str(days_of_supply),
                    "low_inventory_tiers": [{"max_days_inclusive": "14", "fee_per_unit": "0.89"}],
                    "aged_storage_tiers": [{"min_days_inclusive": "180", "fee_per_unit": "1.50"}],
                    "high_return_threshold_rate": "0.04",
                    "return_processing_fee_per_unit": "2.00",
                },
                "fees": [
                    {
                        "fee_id": "amz_referral",
                        "type": "rate",
                        "basis": "tax_inclusive_buyer_pay",
                        "rate": "0.15",
                        "refund_fee_retention_rate": "0.20",
                        "refund_fee_retention_cap": "5",
                    }
                ],
            }
        )
        self.assertEqual(ppfc_res["status"], "calculated")
        self.assertGreater(Decimal(ppfc_res["profit_bridge"]["operating_profit"]), Decimal("0"))

        fx_res = ppfc_fx.calculate(
            {
                "reporting_currency": "USD",
                "opening_cash": "12000",
                "fx_rates": {
                    "CNY": {"transaction_rate": "0.14", "settlement_rate": "0.141", "psp_spread_rate": "0.002"},
                    "EUR": {"transaction_rate": "1.10", "settlement_rate": "1.08", "psp_spread_rate": "0.008"},
                },
                "reserve_policy": {"reserve_rate": "0.15", "hold_days": 14},
                "cash_flows": [
                    {
                        "flow_id": "PROC-PO-1",
                        "occurred_at": "2026-08-11T00:00:00Z",
                        "currency": "CNY",
                        "direction": "outflow",
                        "amount": str(order_qty * 185),
                    },
                    {
                        "flow_id": "PAYOUT-EU-1",
                        "occurred_at": "2026-08-25T00:00:00Z",
                        "settlement_at": "2026-08-28T00:00:00Z",
                        "currency": "EUR",
                        "direction": "inflow",
                        "amount": str(order_qty * 40),
                    },
                ],
            }
        )
        self.assertGreater(Decimal(fx_res["peak_reserve_held"]), Decimal("0"))
        buy_box_ok = ppfc_games.amazon_buy_box_and_fair_pricing_guard(
            {
                "proposed_price": "85",
                "external_reference_price": "84",
                "fair_pricing_tolerance_rate": "0.05",
            }
        )
        self.assertEqual(buy_box_ok["status"], "validated")

        # 5) AAMO parent-child halo + organic flywheel + learning floor + saturation/cannibalization allocation + PLCO variant check
        parent_orders = [
            {
                "order_id": f"H-{i}",
                "currency": "USD",
                "maturity": "mature",
                "parent_asin": "PARENT-HERO",
                "promoted_sku": "SKU-HERO",
                "purchased_sku": "SKU-HERO" if i % 5 == 0 else "SKU-PROFIT",
                "gross_revenue": "35" if i % 5 == 0 else "85",
                "discount": "0",
                "refund": "2" if i % 5 == 0 else "4",
                "chargeback": "0",
                "tax": "0",
                "cogs": "18" if i % 5 == 0 else "26",
                "fulfillment": "6",
                "platform_fee": "5.25" if i % 5 == 0 else "12.75",
                "service_cost": "1",
                "ad_spend": "12" if i % 5 == 0 else "2",
            }
            for i in range(100)
        ]
        halo_res = aamo_profit.restate(parent_orders)
        self.assertTrue(halo_res["parent_halo_ledger"]["PARENT-HERO"]["parent_viable"])
        self.assertEqual(halo_res["parent_halo_ledger"]["PARENT-HERO"]["loss_leader_child_skus"], ["SKU-HERO"])

        variant_check = plco_variant.evaluate(
            {
                "product_identity": "PARENT-HERO",
                "variants": [
                    {
                        "variant_id": "SKU-HERO",
                        "product_identity": "PARENT-HERO",
                        "attributes": {"color": "black"},
                        "inventory": 150,
                        "variant_role": "hero_traffic",
                        "unit_contribution": -5.0,
                    },
                    {
                        "variant_id": "SKU-PROFIT",
                        "product_identity": "PARENT-HERO",
                        "attributes": {"color": "gold"},
                        "inventory": 300,
                        "variant_role": "core_profit",
                        "unit_contribution": 33.25,
                    },
                ],
            }
        )
        self.assertEqual(variant_check["status"], "pass")

        media_res = aamo_media.fit(
            {
                "spend": [100, 200, 300, 400, 500, 600, 600, 600, 600, 600, 600, 600],
                "outcome": [250, 450, 620, 760, 880, 980, 1000, 1010, 1020, 1030, 1035, 1040],
                "organic_outcome": [50, 100, 180, 280, 400, 580, 820, 1100, 1400, 1750, 2100, 2500],
                "flywheel_lag": 1,
            }
        )
        self.assertEqual(media_res["flywheel_diagnostics"]["flywheel_status"], "directional_flywheel_signal")

        learn_res = aamo_econ.calculate(
            {
                "mode": "cpa",
                "revenue": float(ppfc_res["revenue_bridge"]["recognized_net_revenue"]),
                "pre_ad_cm_rate": 0.35,
                "actions": 80,
                "cpa": 12.0,
                "learning_conversion_floor": 50,
                "observed_weekly_conversions": 80,
            }
        )
        self.assertEqual(learn_res["automation_learning_guard"]["learning_status"], "learning_sufficient")

        budget_cap = min(float(ppfc_res["profit_bridge"]["allowable_ad_spend"]), 5000.0)
        alloc_res = aamo_alloc.allocate(
            {
                "budget": round(budget_cap // 100 * 100, 2),
                "candidates": [
                    {
                        "id": "SP_EXACT",
                        "step": 100,
                        "max_budget": 4000,
                        "marginal_contribution_per_currency": 0.45,
                        "diminishing_decay": 0.8,
                    },
                    {
                        "id": "SP_BROAD",
                        "step": 100,
                        "max_budget": 4000,
                        "marginal_contribution_per_currency": 0.42,
                        "diminishing_decay": 1.2,
                    },
                ],
                "cannibalization_pairs": [{"campaigns": ["SP_EXACT", "SP_BROAD"], "overlap_penalty": 0.15}],
            }
        )
        self.assertEqual(alloc_res["decision"], "Allocate")

        # 6) LTMA offline compliance matrix screening passes mandatory cert checks -> cleared for CIDM
        ltma_ok = ltma_domains.screen_compliance_matrix(
            {
                "jurisdiction": "US",
                "as_of_date": "2026-11-30",
                "product_attributes": ["wireless_rf", "lithium_battery"],
                "held_certifications": ["UN38.3", "MSDS", "1.2m_drop_test", "FCC_ID_or_SDoC"],
                "marketing_copy": "Wireless smart home sensor with USB-C rechargeable battery",
            }
        )
        self.assertEqual(ltma_ok["status"], "review_required")
        self.assertEqual(ltma_ok["missing_certifications"], [])

        # 7) CIDM scalable portfolio selection across 120 candidates under FX cash capacity constraint
        candidates = [
            {
                "id": "PARENT-HERO",
                "name": "Hero Sensor Kit",
                "score": 88,
                "confidence": "high",
                "investment": float(fx_res["peak_funding_required"]) + 2000.0,
                "operational_load": 3,
                "category": "smart_home",
                "platform": "Amazon",
                "supplier": "SUP-A",
                "redline": False,
            },
            {
                "id": "BLOCKED-BY-LTMA",
                "name": "Unregistered Medical Sensor",
                "score": 96,
                "confidence": "high",
                "investment": 5000.0,
                "operational_load": 2,
                "category": "health",
                "platform": "Amazon",
                "supplier": "SUP-B",
                "redline": True,
            },
        ] + [
            {
                "id": f"CAND-{i:03d}",
                "name": f"Candidate {i}",
                "score": 65 + (i % 15),
                "confidence": "medium",
                "investment": 6000.0,
                "operational_load": 2,
                "category": f"cat-{i % 6}",
                "platform": "Amazon" if i % 2 == 0 else "TikTok Shop",
                "supplier": f"SUP-{i % 8}",
                "redline": False,
            }
            for i in range(118)
        ]
        portfolio_res = cidm_portfolio.select(
            {
                "constraints": {"desired_items": 5, "budget": 60000, "max_operational_load": 15},
                "candidates": candidates,
            }
        )
        selected_ids = {item["id"] for item in portfolio_res["selected"]}
        self.assertEqual(portfolio_res["solver_mode"], "scalable_beam_local_search")
        self.assertIn("PARENT-HERO", selected_ids)
        self.assertNotIn("BLOCKED-BY-LTMA", selected_ids)

        # 8) ERDG streaming cash closure + E0-E8 layers + v2 handoffs + decision cycle + COPO posture synthesis
        stream_cash = erdg_cash_stream.aggregate_stream(
            (
                {
                    "entry_id": f"CASH-{i}",
                    "currency": "USD",
                    "occurred_at": f"2026-08-{(i % 20) + 1:02d}T00:00:00Z",
                    "direction": "inflow" if i % 2 == 0 else "outflow",
                    "amount": "10",
                }
                for i in range(4000)
            ),
            currency="USD",
            opening_cash="12000",
        )
        self.assertEqual(stream_cash["ending_cash"], "12000")

        layers_res = erdg_layers.calculate(
            {
                "currency": "USD",
                "tax_basis": "net_of_pass_through",
                "economic_mode": "marginal",
                "amounts": {
                    "gross_sales": ppfc_res["revenue_bridge"]["gross_revenue"],
                    "discounts": ppfc_res["revenue_bridge"]["discounts"],
                    "refunds": ppfc_res["revenue_bridge"]["refunds"],
                    "taxes_and_withholding": ppfc_res["revenue_bridge"]["pass_through_tax"],
                    "product_cost": str(Decimal("26") * Decimal(str(order_qty))),
                    "freight_cost": str(flow_res["total_cost"]),
                    "platform_fees": ppfc_res["fees"]["amz_referral"],
                    "advertising_cost": str(order_qty * 8),
                },
            }
        )
        self.assertGreater(Decimal(layers_res["layers_exact"]["E7"]), Decimal("0"))

        h1 = _make_handoff(
            msg_id="MSG-D10-D07",
            src_id="D10",
            src_auth="creator_affiliate",
            dst_id="D07",
            dst_auth="replenishment",
            phase="fulfill",
            gate_id="G3_LAUNCH_READINESS",
            calc_ref="CAL-CAPM-PULSE",
            payload_obj=capm_res,
        )
        h2 = _make_handoff(
            msg_id="MSG-D07-D06",
            src_id="D07",
            src_auth="replenishment",
            dst_id="D06",
            dst_auth="pricing",
            phase="launch",
            gate_id="G3_LAUNCH_READINESS",
            calc_ref="CAL-LIFD-FLOW",
            payload_obj={"rop": repl_res["reorder_point"], "dos": str(days_of_supply)},
        )
        h3 = _make_handoff(
            msg_id="MSG-D06-D09",
            src_id="D06",
            src_auth="pricing",
            dst_id="D09",
            dst_auth="advertising",
            phase="acquire",
            gate_id="G4_ACTION_QUALIFICATION",
            calc_ref="CAL-PPFC-ECON",
            payload_obj=ppfc_res["profit_bridge"],
        )
        for env in (h1, h2, h3):
            self.assertEqual(erdg_handoff.validate(env), [])

        cycle = {
            "cycle_id": "CYCLE-JOINT-2026-11",
            "cycle_version": "v2",
            "architecture_version": "CBDS-ARCH-2026.07",
            "decision_object": {
                "object_id": "PARENT-HERO",
                "object_version": "v1",
                "country": "US",
                "platform": "Amazon",
                "category": "smart_home",
            },
            "orchestration_mode": "hybrid",
            "current_phase": "acquire",
            "participants": [
                {"domain_id": d, "role": "decision_owner", "availability": "current", "status": "completed"}
                for d in ("D01", "D05", "D06", "D07", "D08", "D09", "D10")
            ]
            + [{"domain_id": "D14", "role": "orchestrator", "availability": "current", "status": "completed"}],
            "stages": [
                {
                    "stage_id": "STG-1-PREP",
                    "phase": "qualify",
                    "dependencies": [],
                    "participant_domains": ["D05", "D10", "D07", "D06"],
                    "status": "completed",
                    "required_packet_types": ["constraint", "decision"],
                },
                {
                    "stage_id": "STG-2-MARKET",
                    "phase": "acquire",
                    "dependencies": ["STG-1-PREP"],
                    "participant_domains": ["D08", "D09", "D01"],
                    "status": "completed",
                    "required_packet_types": ["constraint", "decision"],
                },
            ],
            "gates": [
                {
                    "gate_id": "G2_PRODUCT_SUPPLY_ACCESS",
                    "status": "passed",
                    "required_stage_ids": ["STG-1-PREP"],
                    "blocking_reasons": [],
                    "recovery_requirements": [],
                },
                {
                    "gate_id": "G3_LAUNCH_READINESS",
                    "status": "passed",
                    "required_stage_ids": ["STG-1-PREP", "STG-2-MARKET"],
                    "blocking_reasons": [],
                    "recovery_requirements": [],
                },
            ],
            "current_effective_decisions": [
                {
                    "decision_id": "DEC-D01",
                    "owner_domain_id": "D01",
                    "decision_type": "investment",
                    "state": "validated",
                    "version": "v1",
                },
                {
                    "decision_id": "DEC-D06",
                    "owner_domain_id": "D06",
                    "decision_type": "pricing_profit",
                    "state": "validated",
                    "version": "v1",
                },
            ],
            "lineage": {
                "cycle_input_hash": _sha256(batch_summary),
                "cycle_state_hash": _sha256(layers_res),
            },
        }
        self.assertEqual(erdg_cycle.validate(cycle), [])

        contract_payload = {
            "erdg_contract": "ERDG-CONTRACT-2026.07",
            "mode": "multi",
            "decision_type": "investment",
            "decision_owner": "category-investment-decision",
            "participating_skills": [
                "category-investment-decision",
                "creator-affiliate-partnership-management",
                "logistics-inventory-fulfillment-decision",
                "pricing-profit-finance-cashflow-decision",
                "advertising-analysis-measurement-optimization",
                "platform-store-listing-conversion",
                "legal-tax-intellectual-property-market-access-decision",
            ],
            "runtime_versions": {
                "category-investment-decision": "CIDM-2026.07",
                "creator-affiliate-partnership-management": "CAPM-2026.07",
                "logistics-inventory-fulfillment-decision": "LIFD-2026.07",
                "pricing-profit-finance-cashflow-decision": "PPFC-2026.07",
                "advertising-analysis-measurement-optimization": "AAMO-2026.07",
                "platform-store-listing-conversion": "PLCO-2026.07",
                "legal-tax-intellectual-property-market-access-decision": "LTMA-2026.07",
            },
            "participant_results": {
                "category-investment-decision": {"status": "contributed"},
                "creator-affiliate-partnership-management": {"status": "contributed"},
                "logistics-inventory-fulfillment-decision": {"status": "contributed"},
                "pricing-profit-finance-cashflow-decision": {"status": "contributed"},
                "advertising-analysis-measurement-optimization": {"status": "contributed"},
                "platform-store-listing-conversion": {"status": "contributed"},
                "legal-tax-intellectual-property-market-access-decision": {"status": "contributed"},
            },
            "professional_core": {
                "object_boundary": "PARENT-HERO@v1 US Amazon",
                "conclusion": "Controlled launch with two-echelon 3PL->FBA and parent halo guard",
                "evidence_summary": ["E1"],
                "counterevidence": ["E2"],
                "commercial_constraints": ["FX reserve lockup and allowable ad spend"],
                "risks_and_redlines": ["LTMA FCC/UN38.3 verified; hero variant stockout watched"],
                "actions": ["Execute proposed 3PL->FBA replenishment and capped SP allocation"],
                "success_conditions": ["Mature parent contribution > 0 and TACOS trending down"],
                "stop_conditions": ["DOS < 14 or hero stockout or negative marginal contribution"],
                "limitations_and_missing_data": ["L4 real-world calibration pending"],
            },
            "objects": [
                {"canonical_id": "PARENT-HERO", "country": "US", "platform": "Amazon", "category": "smart_home", "lifecycle": "launch"}
            ],
            "evidence": [
                {
                    "id": "E1",
                    "source_skill": "pricing-profit-finance-cashflow-decision",
                    "evidence_type": "authorized_fixture",
                    "evidence_class": "direct",
                    "source_ref": "batch:orders",
                    "observed_at": "2026-08-11",
                    "fingerprint": _sha256(parent_hero_batch),
                },
                {
                    "id": "E2",
                    "source_skill": "advertising-analysis-measurement-optimization",
                    "evidence_type": "authorized_fixture",
                    "evidence_class": "direct",
                    "source_ref": "halo:hero_loss_leader",
                    "observed_at": "2026-08-11",
                    "fingerprint": _sha256(halo_res),
                },
            ],
            "claims": [
                {
                    "id": "C1",
                    "producer_skill": "category-investment-decision",
                    "claim_domain": "investment",
                    "state": "validated",
                    "object_id": "PARENT-HERO",
                    "evidence_ids": ["E1", "E2"],
                    "allowed_uses": ["decision_support"],
                    "forbidden_uses": ["external_write"],
                    "effective_now": True,
                }
            ],
            "calculations": [
                {
                    "id": "CAL1",
                    "calculator": "calculate_pricing_economics.py",
                    "input_hash": _sha256(ppfc_res),
                    "output_hash": _sha256(layers_res),
                    "status": "complete",
                }
            ],
            "required_calculation_ids": ["CAL1"],
            "unresolved_redlines": [],
            "adjustments": [],
            "handoff_envelopes": [h1, h2, h3],
        }
        self.assertEqual(erdg_contract.validate(contract_payload), [])

        # Synthesize COPO operating posture using real Ed25519-signed ERDG ledger
        ledger = json.loads(
            (ROOT / "cross-domain-operating-posture-orchestration/evaluations/fixtures/trusted-packet-ledger.json").read_text()
        )
        route = copo.route_scenario("scale_readiness", "S1")
        receipts = [_signed_receipt(owner) for owner in route["required_owners"]]
        gates = {g: "passed" for g in route["gates"]}
        posture = copo.posture_qualification(
            route, receipts, gates, "comparable", "scale", cycle_id="C1", now="2026-08-11T00:00:00Z", trusted_ledger=ledger
        )
        self.assertEqual(posture["status"], "owner_approval_pending")
        self.assertFalse(posture["external_write"])

    def test_02_joint_failure_cascading_ltma_redline_and_lifd_fx_squeeze(self):
        # Mutation A: LTMA missing FCC_ID_or_SDoC + redline claim blocks -> CIDM redline excludes -> COPO posture blocked
        ltma_blocked = ltma_domains.screen_compliance_matrix(
            {
                "jurisdiction": "US",
                "as_of_date": "2026-11-30",
                "product_attributes": ["wireless_rf", "lithium_battery"],
                "held_certifications": ["UN38.3", "MSDS", "1.2m_drop_test"],
                "marketing_copy": "FDA approved wireless gadget",
            }
        )
        self.assertEqual(ltma_blocked["status"], "blocked_screening_gap")
        self.assertIn("FCC_ID_or_SDoC", ltma_blocked["missing_certifications"])

        ledger = json.loads(
            (ROOT / "cross-domain-operating-posture-orchestration/evaluations/fixtures/trusted-packet-ledger.json").read_text()
        )
        route = copo.route_scenario("scale_readiness", "S1")
        receipts = [_signed_receipt(owner) for owner in route["required_owners"]]
        gates = {g: "passed" for g in route["gates"]}
        gates[route["gates"][0]] = "blocked"
        posture_blocked = copo.posture_qualification(
            route, receipts, gates, "comparable", "scale", cycle_id="C1", now="2026-08-11T00:00:00Z", trusted_ledger=ledger
        )
        self.assertEqual(posture_blocked["status"], "blocked")

        # Mutation B: LIFD DOS drops to 8 (triggering low-inventory penalty in PPFC) + PLCO hero stockout drag
        ppfc_low_dos = ppfc_econ.calculate_scenario(
            {
                "currency": "USD",
                "price": "25",
                "quantity": "100",
                "discount_rate": "0",
                "pass_through_tax_rate": "0",
                "refund_rate": "0.10",
                "product_cogs": "10",
                "fulfillment_cost": "7",
                "ad_spend": "500",
                "inventory_fee_schedule": {
                    "days_of_supply": "8",
                    "low_inventory_tiers": [{"max_days_inclusive": "14", "fee_per_unit": "1.50"}],
                    "high_return_threshold_rate": "0.05",
                    "return_processing_fee_per_unit": "3.00",
                },
                "fees": [{"fee_id": "ref", "type": "rate", "basis": "item_plus_shipping", "rate": "0.15"}],
            }
        )
        # Verify low_inventory_fee + high_return_processing_fee erode contribution
        self.assertEqual(ppfc_low_dos["inventory_fee_bridge"]["low_inventory_fee"], "150")
        self.assertEqual(ppfc_low_dos["inventory_fee_bridge"]["high_return_processing_fee"], "15")

        plco_bad = plco_variant.evaluate(
            {
                "product_identity": "PARENT-HERO",
                "variants": [
                    {
                        "variant_id": "SKU-HERO",
                        "product_identity": "PARENT-HERO",
                        "attributes": {"color": "black"},
                        "inventory": 0,
                        "variant_role": "hero_traffic",
                        "unit_contribution": -5.0,
                    }
                ],
            }
        )
        self.assertEqual(plco_bad["status"], "fail")
        self.assertEqual(plco_bad["issues"][0]["issue"], "hero_variant_stockout_drag")

    def test_03_joint_compiled_deliverable_passes_domain_and_report_quality_gates(self):
        joint_report = """# 联合经营决策报告：PARENT-HERO (US Amazon)

## 执行摘要
决策结论：`proposed`（Controlled Launch）。一句话理由：5,000 单父体连带净贡献为正且 3PL→FBA 路线与 LTMA 离线合规门槛通过，但受 L4 真实回放未完成约束仅限小步可控放量。主决策 Skill：`category-investment-decision`；运行时：`CIDM-2026.07`、`CAPM-2026.07`、`LIFD-2026.07`、`PPFC-2026.07`、`AAMO-2026.07`、`PLCO-2026.07`、`LTMA-2026.07`、`COPO-2026.07`。

## 对象与边界
对象为 US/Amazon `PARENT-HERO@v1`，国家/平台：US/Amazon，生命周期：launch，适用范围为父体旗下引流变体与核心利润变体组合；证据截止：2026-11-30。缺失数据：L4 授权真实盲评回放；决策影响为限制至首期补货与预算上限内验证。

## 证据与反证
E1 5,000 单流式订单显示父体 `parent_viable=true` 且 3PL→FBA 较直发分仓成本更低；E2 LTMA 离线合规矩阵完成 `UN38.3`/`MSDS`/`FCC_ID_or_SDoC` 核验。反对证据：`SKU-HERO` 单体广告后贡献为负。替代解释：自然排名斜率提升可能受季节性扰动而非纯广告飞轮。A1 假设 EUR 结汇波动与 14 天储备金维持在 2% 容忍带内，推翻条件为 FX 滑点超 3% 或引流变体断货。

## 经济与计算
C1 使用 `batch_calibration_engine.py`、`replenishment.py`、`multi_warehouse_flow.py`、`calculate_pricing_economics.py`、`calculate_fx_cash_bridge.py`，输入：订单流、交期与需求分布、tax_stack、FX 汇率与储备金、币种 USD；输入哈希 `sha256:joint-in`，输出哈希 `sha256:joint-out`，可复算：是。经济与计算显示父体贡献与峰值现金承压可控，未解决红线：否。

## 根因
跨域根因分析确认单变体表面亏损源于父体引流角色分工而非产品盈利失效；LTMA 证书齐全且无高危医疗宣称。推翻条件为引流款库存归零（`hero_variant_stockout_drag`）或 DOS 跌破 14 天触发低库存罚金。

## 主权与联动
主权越界：否。domain=`category-investment-decision`、packet_id=`PKT-JOINT-01`、version=`v1`、status=`proposed`、evidence_ids=`E1,E2`、calculation_ids=`C1`、owner=`运营与采购负责人`、valid_until=`2026-12-30`、recompute_trigger=`days_of_supply<14_or_fx_drift>3%`。允许用途：受控 3PL→FBA 首期补货与预算上限内测试；禁止用途：擅自突破资金峰值、越权修改非本域结论或自动外部写入。

## 行动计划
动作对象：`PARENT-HERO` 补货与广告预算；幅度：按 `replenishment.py` 联合分布建议量走 `CN-SZ -> US-3PL-LA -> FBA-ONT8`，广告按 `allocate_budget.py` 上限投放；责任人：运营与采购负责人；观察窗：14 天成熟窗。成功条件：成熟父体贡献利润率 > 15% 且英雄变体不断货。停止条件：任一 LTMA 红线触发、DOS < 14 天导致边际转负或 FX 滑点超限。回滚：回退至保守出价与仅 3PL 缓冲库存策略，保留历史版本血缘。

## 国家/平台与动态事实
国家/平台为 US/Amazon；动态事实、平台费率与认证规则执行时核验，核验日期：2026-11-30。

## 自检摘要
伪造事实：否；因果越界：否；隐私违规：否；未用平台归因或自然斜率冒充因果增量，缺失数据已显式保留影响并设定重算触发器。
"""
        dq = domain_quality.validate_text(joint_report, "cross-domain-operating-posture-orchestration", handoff=True)
        self.assertEqual(dq["status"], "PASS", dq)
        rq = report_quality.score_report(joint_report, "contract")
        self.assertEqual((rq["result"], rq["score"]), ("PASS", 100.0), rq)


if __name__ == "__main__":
    unittest.main(verbosity=2)
