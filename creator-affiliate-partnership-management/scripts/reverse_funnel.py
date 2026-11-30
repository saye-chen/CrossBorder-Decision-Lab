#!/usr/bin/env python3
"""Compute a conservative CAPM outreach funnel."""
import argparse
import math
from capm_common import emit, load_json, require_number, sha256_json


def calculate(data: dict) -> dict:
    target = math.ceil(require_number(data.get("target_deliveries"), "target_deliveries", minimum=1))
    stages = data.get("stages")
    if not isinstance(stages, list) or not stages:
        raise ValueError("stages must be a non-empty list")
    required = target
    trace = []
    for stage in reversed(stages):
        name = str(stage.get("name", "")).strip()
        rate = require_number(stage.get("rate"), f"stage[{name}].rate", minimum=1e-12, maximum=1.0)
        downstream = required
        required = math.ceil(required / rate)
        trace.append({"stage": name, "rate": rate, "required_inputs": required, "required_outputs": downstream})
    out = {"target_deliveries": target, "required_candidates": required, "trace": list(reversed(trace)),
           "input_hash": sha256_json(data)}
    if "unit_sample_landed_cost" in data or "viral_hit_rate" in data:
        sample_stage = data.get("sample_stage_name", "sample_shipped")
        sample_units = next(
            (row["required_outputs"] for row in out["trace"] if row["stage"] == sample_stage),
            required,
        )
        unit_sample = require_number(data.get("unit_sample_landed_cost", 0.0), "unit_sample_landed_cost", minimum=0.0)
        total_sample_cost = sample_units * unit_sample
        viral_rate = require_number(data.get("viral_hit_rate", 0.0), "viral_hit_rate", minimum=0.0, maximum=1.0)
        half_life = require_number(data.get("content_half_life_days", 7.0), "content_half_life_days", minimum=0.1)
        peak_daily = require_number(data.get("viral_peak_daily_units", 0.0), "viral_peak_daily_units", minimum=0.0)
        horizon_days = int(require_number(data.get("horizon_days", 14), "horizon_days", minimum=1))
        expected_virals = target * viral_rate
        daily_pulse = [
            round(expected_virals * peak_daily * (0.5 ** (day / half_life)), 4)
            for day in range(horizon_days)
        ]
        out["sample_burn_and_pulse"] = {
            "sample_units_required": sample_units,
            "total_sample_burn_cost": round(total_sample_cost, 6),
            "effective_sample_cost_per_delivery": round(total_sample_cost / target, 6),
            "expected_viral_videos": round(expected_virals, 4),
            "content_half_life_days": half_life,
            "cumulative_proposed_demand_pulse_units": round(sum(daily_pulse), 4),
            "daily_proposed_demand_pulse": daily_pulse,
            "handoff_target": "logistics-inventory-fulfillment-decision",
            "handoff_status": "proposed",
        }
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("input", nargs="?"); a = p.parse_args(); emit(calculate(load_json(a.input)))
