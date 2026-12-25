"""Classify the domain source inventory for comparison with observed test calls.

This is an offline evidence index, not a plugin loader. Never import arbitrary
candidate paths, execute their top-level code, or equate a call with validity.
"""

import ast
import json
from pathlib import Path

from professional_review import OWNERS, inventory, source
from run_starter import TASKS

# Review by owner and file, never grant a role solely from a filename prefix.
# A native model can be callable in its own domain without a common CLI contract.
ROLES = {
    "CIDM": {
        "analysis": "analyze_report_delta analyze_voc candidate_funnel comprehension_test_scorer evaluate_experiment opportunity_models opportunity_signal_engine opportunity_signals portfolio_break_even portfolio_selector profit_model reverse_funnel score_engine",
        "workflow": "opportunity_decision_pipeline reality_recovery reality_recovery_engine replay_sample_selector",
        "support": "compile_reading_plan evidence_adapter workspace_manager",
        "control": "gate_b_blind_review independent_opportunity_oracles report_quality_gate",
    },
    "CIM": {
        "analysis": "compare_snapshots compute_competitive_metrics detect_changes evaluate_competitive_decision evaluate_learning_loop",
        "support": "snapshot_schema",
    },
    "PIPM": {
        "analysis": "compute_decision_impact_closure compute_product_change_impact evaluate_product_models",
        "control": "evaluate_temporary_contract_migration execute_golden_professional_chains run_golden_evaluations run_wp8_evaluations",
        "workflow": "update_continuous_product_decision",
    },
    "SPPQ": {
        "analysis": "advanced_quality_models decision_engines evaluate_sppq_models",
        "control": "independent_oracles run_evaluation_catalog",
        "support": "normalize_dirty_inputs sppq_core",
        "workflow": "update_continuous_decision",
    },
    "LTMA": {"analysis": "decision_engine evaluate_professional_domains"},
    "PPFC": {
        "analysis": "calculate_dynamic_freight calculate_fx_cash_bridge calculate_incremental_economics calculate_pricing_economics compute_parameter_change_impact evaluate_business_model_scenario evaluate_mixed_batch_scenario evaluate_platform_pricing_games reconcile_economic_ledger resolve_dynamic_parameters route_pricing_model",
        "control": "evaluate_consumer_financial_boundaries",
        "support": "ppfc_common",
        "workflow": "update_continuous_decision",
    },
    "LIFD": {
        "analysis": "cost_to_serve demand_forecast inventory_allocation inventory_ledger lead_time_service logistics_economics multi_warehouse_flow network_routing order_capacity replenishment reverse_exit traceability_recall warehouse_capacity",
        "support": "common",
        "workflow": "decision_state",
    },
    "PLCO": {
        "analysis": "calculate_recoverable_value check_cross_layer_consistency compare_page_versions decompose_conversion_funnel evaluate_hard_gates evaluate_listing_experiment evaluate_variant_structure rank_repair_actions",
        "control": "evaluate_task_coverage",
        "support": "d08_common plco_common",
    },
    "AAMO": {
        "analysis": "aamo_statistics ad_economics allocate_budget design_incrementality_experiment estimate_causal_incrementality estimate_media_response evaluate_incrementality marginal_analysis mature_profit"
    },
    "CAPM": {
        "analysis": "affiliate_order_reconciliation evaluate_capm_decision operating_models partnership_economics portfolio_concentration reverse_funnel",
        "support": "capm_common",
        "workflow": "decision_state",
        "control": "generate_evaluation_catalog",
    },
    "VLB": {
        "analysis": "score_video unit_economics",
        "support": "handoff_contracts prepare_video_link",
    },
    "MBCM": {
        "analysis": "aggregate_customer_economics brand_investment_scenarios brand_value_bridge campaign_economics capacity_stress causal_effects channel_curve_estimation channel_response clearance_exit_economics evaluate_marketing_decision experiment_design incident_recovery_quantification incrementality_bridge offer_economics offer_response_optimization pull_forward_cannibalization resource_portfolio risk_and_sensitivity seasonality_competition uncertainty_engine",
        "support": "mbcm_common statistics_common",
        "workflow": "decision_state",
        "control": "generate_evaluation_catalog",
    },
    "CIG": {
        "analysis": "analyze_cohort_retention analyze_lifecycle_transitions calculate_clv evaluate_growth_decision evaluate_growth_experiment evaluate_growth_governance evaluate_uplift_ranking rank_next_best_actions reconcile_customer_revenue"
    },
    "COPO": {
        "workflow": "copo evaluate_scenario_case",
        "control": "run_behavior_mutations run_mutation_suite",
    },
    "ECAE": {
        "analysis": "adjust_multiplicity apply_covariate_adjustment calculate_incremental_economics calculate_mde_precision calculate_sample_size compute_invalidation_closure evaluate_cluster_effect evaluate_did evaluate_doubly_robust_effect evaluate_guardrails evaluate_heterogeneous_effect evaluate_long_term_surrogate evaluate_randomized_effect evaluate_rdd_iv evaluate_sensitivity evaluate_sequential_result evaluate_switchback evaluate_switchback_sensitivity evaluate_synthetic_counterfactual evaluate_transportability grade_causal_claim",
        "control": "compare_legacy_f01 evaluate_consumer_handoff evaluate_consumer_production_run evaluate_consumer_rollback probe_backend_environment run_backend_development_qualification run_native_method_parity run_simulation_evaluations verify_backend_runtime",
        "support": "backend_contract domain_consumer_adapter ecae_common run_scientific_backend",
    },
    "LCCA": {
        "analysis": "convert_quantity evaluate_comparability evaluate_dynamic_fact evaluate_migration grade_transferability",
        "support": "lcca_common",
        "control": "evaluate_consumer_handoff evaluate_rollback",
    },
}


def catalog():
    declared = {}
    for owner, groups in ROLES.items():
        for role, names in groups.items():
            for name in names.split():
                key = owner, name
                if key in declared:
                    raise ValueError(f"duplicate classification {key}")
                declared[key] = role
    bindings = {v[0]: task for task, v in TASKS.items()}
    rows = {}
    for code, bundle in inventory().items():
        for asset in bundle["assets"]:
            if asset["role"] != "candidate":
                continue
            path = asset["path"]
            key = code, Path(path).stem
            if key not in declared:
                raise ValueError(f"unreviewed asset {path}")
            role = declared.pop(key)
            tree = ast.parse(source(path))
            public = {
                node.name: ast.unparse(node.args)
                for node in tree.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and not node.name.startswith("_")
            }
            task = bindings.get(path)
            if task and (role != "analysis" or code not in OWNERS[task]):
                raise ValueError("wrong calculator authority")
            rows[path] = dict(
                owner=code,
                role=role,
                source_hash=asset["content"],
                interfaces=public,
                common_task=task,
                external_write=False,
                production_approved=False,
            )
    if declared or not set(bindings) <= set(rows):
        raise ValueError("orphan classification or task")
    return rows


if __name__ == "__main__":
    print(json.dumps(catalog(), ensure_ascii=False, sort_keys=True, indent=2))
