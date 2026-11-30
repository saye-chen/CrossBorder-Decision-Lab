#!/usr/bin/env python3
"""Select a constrained candidate portfolio without changing base model scores."""

import itertools
import json
import math
import sys
from collections import Counter


CONFIDENCE = {"high": 1.0, "medium": 0.9, "low": 0.75}
EXACT_COMBO_LIMIT = 100_000


def load_input(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def validate(data):
    if not isinstance(data.get("candidates"), list) or not data["candidates"]:
        raise ValueError("candidates must be a non-empty list")
    constraints = data.get("constraints", {})
    desired = int(constraints.get("desired_items", 3))
    max_desired = int(constraints.get("max_desired_items", 200))
    if desired < 1 or desired > max_desired:
        raise ValueError(f"desired_items must be between 1 and {max_desired}")
    seen = set()
    for candidate in data["candidates"]:
        for field in ("id", "name", "score", "investment"):
            if field not in candidate:
                raise ValueError(f"candidate missing required field: {field}")
        if candidate["id"] in seen:
            raise ValueError(f"duplicate candidate id: {candidate['id']}")
        seen.add(candidate["id"])
        if not 0 <= float(candidate["score"]) <= 100:
            raise ValueError(f"score out of range for {candidate['id']}")
        if float(candidate["investment"]) < 0:
            raise ValueError(f"investment must be non-negative for {candidate['id']}")
        confidence = candidate.get("confidence", "medium")
        if confidence not in CONFIDENCE:
            raise ValueError(f"invalid confidence for {candidate['id']}")
    return constraints, desired


def concentration_penalty(combo, constraints):
    penalty = 0.0
    rates = {
        "category": float(constraints.get("penalty_same_category", 4.0)),
        "platform": float(constraints.get("penalty_same_platform", 2.0)),
        "supplier": float(constraints.get("penalty_same_supplier", 3.0)),
    }
    for field, rate in rates.items():
        counts = Counter(item.get(field) for item in combo if item.get(field))
        penalty += sum(math.comb(count, 2) * rate for count in counts.values() if count > 1)
    return penalty


def feasible(combo, constraints):
    budget = float(constraints.get("budget", math.inf))
    max_load = float(constraints.get("max_operational_load", math.inf))
    if sum(float(item["investment"]) for item in combo) > budget:
        return False
    if sum(float(item.get("operational_load", 0)) for item in combo) > max_load:
        return False
    for field, key in (("category", "max_per_category"), ("platform", "max_per_platform")):
        limit = int(constraints.get(key, len(combo)))
        counts = Counter(item.get(field) for item in combo if item.get(field))
        if counts and max(counts.values()) > limit:
            return False
    return True


def utility(combo, constraints):
    adjusted = sum(float(item["score"]) * CONFIDENCE[item.get("confidence", "medium")] for item in combo)
    penalty = concentration_penalty(combo, constraints)
    return adjusted - penalty, adjusted, penalty


def _tie_break(combo, constraints):
    score, adjusted, penalty = utility(combo, constraints)
    investment = sum(float(item["investment"]) for item in combo)
    load = sum(float(item.get("operational_load", 0)) for item in combo)
    return (score, adjusted, -investment, -load, tuple(item["id"] for item in combo)), combo, score, adjusted, penalty


def _build_diverse_pool(eligible, size, budget, max_load, beam_width):
    """Retain high-score, low-cost, low-load, efficiency, and per-dimension candidates."""
    individually_feasible = [
        item for item in eligible
        if float(item["investment"]) <= budget and float(item.get("operational_load", 0)) <= max_load
    ]
    cap = max(beam_width * 6, size * 16)
    if len(individually_feasible) <= cap:
        return sorted(individually_feasible, key=lambda item: item["id"])

    by_score = sorted(
        individually_feasible,
        key=lambda item: (
            -(float(item["score"]) * CONFIDENCE[item.get("confidence", "medium")]),
            float(item["investment"]),
            float(item.get("operational_load", 0)),
            item["id"],
        ),
    )
    by_cost = sorted(
        individually_feasible,
        key=lambda item: (
            float(item["investment"]),
            float(item.get("operational_load", 0)),
            -(float(item["score"]) * CONFIDENCE[item.get("confidence", "medium")]),
            item["id"],
        ),
    )
    by_load = sorted(
        individually_feasible,
        key=lambda item: (
            float(item.get("operational_load", 0)),
            float(item["investment"]),
            -(float(item["score"]) * CONFIDENCE[item.get("confidence", "medium")]),
            item["id"],
        ),
    )
    by_efficiency = sorted(
        individually_feasible,
        key=lambda item: (
            -(float(item["score"]) * CONFIDENCE[item.get("confidence", "medium")]) / max(float(item["investment"]), 1.0),
            float(item["investment"]),
            item["id"],
        ),
    )

    chosen: dict[str, dict] = {}
    slice_size = max(beam_width, cap // 4)
    for bucket in (by_score[:slice_size], by_cost[:slice_size], by_load[:slice_size // 2], by_efficiency[:slice_size // 2]):
        for item in bucket:
            chosen[item["id"]] = item

    # Guarantee both highest-score and cheapest representatives per category/platform/supplier,
    # plus best/cheapest per full (category, platform, supplier) constraint signature.
    for field in ("category", "platform", "supplier"):
        for ordered in (by_score, by_cost, by_load):
            seen_vals = Counter()
            for item in ordered:
                val = item.get(field)
                if val and seen_vals[val] < 3:
                    chosen[item["id"]] = item
                    seen_vals[val] += 1

    for ordered in (by_score, by_cost, by_load):
        seen_sigs = set()
        for item in ordered:
            sig = (item.get("category"), item.get("platform"), item.get("supplier"))
            if sig not in seen_sigs:
                chosen[item["id"]] = item
                seen_sigs.add(sig)

    return [chosen[k] for k in sorted(chosen)]


def _pareto_feasibility_kernel(eligible, size, budget, max_load):
    """Exact feasibility-preserving Pareto kernel grouped by (category, platform, supplier) signature."""
    feasible_singles = [
        item for item in eligible
        if float(item["investment"]) <= budget and float(item.get("operational_load", 0)) <= max_load
    ]
    by_sig = {}
    for item in feasible_singles:
        sig = (item.get("category"), item.get("platform"), item.get("supplier"))
        by_sig.setdefault(sig, []).append(item)

    kernel = []
    for group_items in by_sig.values():
        ordered = sorted(
            group_items,
            key=lambda x: (
                float(x["investment"]),
                float(x.get("operational_load", 0)),
                -(float(x["score"]) * CONFIDENCE[x.get("confidence", "medium")]),
                x["id"],
            ),
        )
        kept = []
        for cand in ordered:
            c_inv = float(cand["investment"])
            c_load = float(cand.get("operational_load", 0))
            dominators = sum(
                1 for prev in kept
                if float(prev["investment"]) <= c_inv + 1e-9
                and float(prev.get("operational_load", 0)) <= c_load + 1e-9
            )
            if dominators < size:
                kept.append(cand)
        kernel.extend(kept)
    return kernel


def _find_feasible_bnb(eligible, size, constraints, budget, max_load, node_budget=60000):
    """Bounded constraint-aware branch-and-bound fallback to avoid beam-width false infeasibility."""
    kernel = _pareto_feasibility_kernel(eligible, size, budget, max_load)
    if len(kernel) < size:
        return None
    max_cat = constraints.get("max_per_category", size)
    max_plat = constraints.get("max_per_platform", size)
    max_sup = constraints.get("max_per_supplier", size)

    def _suffix_inv_bounds(items, k):
        # For index i and remaining r <= k, lower bound = sum of r smallest investments in items[i:].
        # Maintain global sorted investments from i..n iteratively when branching with sorted_suffix.
        n_items = len(items)
        bounds = [[0.0] * (k + 1) for _ in range(n_items + 1)]
        for r in range(1, k + 1):
            bounds[n_items][r] = math.inf
        for idx in range(n_items - 1, -1, -1):
            tail_invs = sorted(float(x["investment"]) for x in items[idx:])
            acc = 0.0
            for r in range(1, k + 1):
                if r <= len(tail_invs):
                    acc += tail_invs[r - 1]
                    bounds[idx][r] = acc
                else:
                    bounds[idx][r] = math.inf
        return bounds

    def _suffix_load_bounds(items, k):
        n_items = len(items)
        bounds = [[0.0] * (k + 1) for _ in range(n_items + 1)]
        for r in range(1, k + 1):
            bounds[n_items][r] = math.inf
        for idx in range(n_items - 1, -1, -1):
            tail_loads = sorted(float(x.get("operational_load", 0)) for x in items[idx:])
            acc = 0.0
            for r in range(1, k + 1):
                if r <= len(tail_loads):
                    acc += tail_loads[r - 1]
                    bounds[idx][r] = acc
                else:
                    bounds[idx][r] = math.inf
        return bounds

    orderings = [
        sorted(kernel, key=lambda x: (float(x["investment"]), float(x.get("operational_load", 0)), x["id"])),
        sorted(kernel, key=lambda x: (float(x.get("operational_load", 0)), float(x["investment"]), x["id"])),
        sorted(kernel, key=lambda x: (-(float(x["score"]) * CONFIDENCE[x.get("confidence", "medium")]), float(x["investment"]), x["id"])),
    ]

    best_row = None
    for ordered in orderings:
        inv_lb = _suffix_inv_bounds(ordered, size)
        load_lb = _suffix_load_bounds(ordered, size)
        cat_counts = Counter()
        plat_counts = Counter()
        sup_counts = Counter()
        chosen = []
        nodes = 0
        solutions_found = 0

        def dfs(start, used_inv, used_load):
            nonlocal nodes, solutions_found, best_row
            rem = size - len(chosen)
            if rem == 0:
                row = _tie_break(tuple(sorted(chosen, key=lambda x: x["id"])), constraints)
                if best_row is None or row[0] > best_row[0]:
                    best_row = row
                solutions_found += 1
                return
            if start + rem > len(ordered) or nodes >= node_budget or solutions_found >= 12:
                return
            if used_inv + inv_lb[start][rem] > budget + 1e-9:
                return
            if used_load + load_lb[start][rem] > max_load + 1e-9:
                return

            for idx in range(start, len(ordered) - rem + 1):
                if nodes >= node_budget or solutions_found >= 12:
                    break
                item = ordered[idx]
                next_inv = used_inv + float(item["investment"])
                if next_inv + inv_lb[idx + 1][rem - 1] > budget + 1e-9:
                    continue
                next_load = used_load + float(item.get("operational_load", 0))
                if next_load + load_lb[idx + 1][rem - 1] > max_load + 1e-9:
                    continue
                cat = item.get("category")
                plat = item.get("platform")
                sup = item.get("supplier")
                if cat and cat_counts[cat] >= max_cat:
                    continue
                if plat and plat_counts[plat] >= max_plat:
                    continue
                if sup and sup_counts[sup] >= max_sup:
                    continue
                nodes += 1
                if cat:
                    cat_counts[cat] += 1
                if plat:
                    plat_counts[plat] += 1
                if sup:
                    sup_counts[sup] += 1
                chosen.append(item)
                dfs(idx + 1, next_inv, next_load)
                chosen.pop()
                if cat:
                    cat_counts[cat] -= 1
                if plat:
                    plat_counts[plat] -= 1
                if sup:
                    sup_counts[sup] -= 1

        dfs(0, 0.0, 0.0)
        if best_row is not None and solutions_found > 0:
            break
    return best_row


def _feasibility_beam(pool, size, constraints, budget, max_load, min_rem_inv, min_rem_load, *, prefer_cheapest=False, beam_width=48):
    """Run beam search with lower-bound feasibility pruning."""
    states = [()]
    for step in range(size):
        rem = size - (step + 1)
        inv_floor = min_rem_inv[rem]
        load_floor = min_rem_load[rem]
        next_states = {}
        for prefix in states:
            prefix_ids = {item["id"] for item in prefix}
            used_budget = sum(float(item["investment"]) for item in prefix)
            used_load = sum(float(item.get("operational_load", 0)) for item in prefix)
            for item in pool:
                if item["id"] in prefix_ids:
                    continue
                next_budget = used_budget + float(item["investment"])
                next_load = used_load + float(item.get("operational_load", 0))
                if next_budget + inv_floor > budget + 1e-9:
                    continue
                if next_load + load_floor > max_load + 1e-9:
                    continue
                cand = tuple(sorted((*prefix, item), key=lambda x: x["id"]))
                if not feasible(cand, constraints):
                    continue
                key = tuple(x["id"] for x in cand)
                if key not in next_states:
                    row = _tie_break(cand, constraints)
                    if prefer_cheapest:
                        rank_key = (-next_budget, -next_load, row[0])
                    else:
                        rank_key = row[0]
                    next_states[key] = (rank_key, row)
        if not next_states:
            return None
        ranked = sorted(next_states.values(), key=lambda pair: pair[0], reverse=True)[:beam_width]
        states = [pair[1][1] for pair in ranked]
    return max((_tie_break(st, constraints) for st in states), key=lambda row: row[0])


def _beam_local_search(eligible, size, constraints, beam_width=48):
    """Scalable deterministic beam search + feasibility fallback + 1-swap refinement."""
    budget = float(constraints.get("budget", math.inf))
    max_load = float(constraints.get("max_operational_load", math.inf))
    if size == 0 or len(eligible) < size:
        return None

    pool = _build_diverse_pool(eligible, size, budget, max_load, beam_width)
    if len(pool) < size:
        return None

    sorted_invs = sorted(float(item["investment"]) for item in pool)
    sorted_loads = sorted(float(item.get("operational_load", 0)) for item in pool)
    min_rem_inv = [0.0]
    min_rem_load = [0.0]
    for idx in range(size):
        min_rem_inv.append(min_rem_inv[-1] + sorted_invs[idx])
        min_rem_load.append(min_rem_load[-1] + sorted_loads[idx])

    best_row = _feasibility_beam(
        pool, size, constraints, budget, max_load, min_rem_inv, min_rem_load,
        prefer_cheapest=False, beam_width=beam_width,
    )
    if best_row is None:
        best_row = _feasibility_beam(
            pool, size, constraints, budget, max_load, min_rem_inv, min_rem_load,
            prefer_cheapest=True, beam_width=max(beam_width, 64),
        )
    if best_row is None:
        best_row = _find_feasible_bnb(eligible, size, constraints, budget, max_load)
    if best_row is None:
        return None

    swap_candidates = pool if len(eligible) <= len(pool) else sorted(
        {item["id"]: item for item in (*pool, *_pareto_feasibility_kernel(eligible, size, budget, max_load))}.values(),
        key=lambda x: x["id"],
    )
    best_combo = list(best_row[1])
    chosen_ids = {item["id"] for item in best_combo}
    # 1-swap deterministic local improvement pass
    improved = True
    passes = 0
    while improved and passes < 4:
        improved = False
        passes += 1
        for pos in range(len(best_combo)):
            for cand in swap_candidates:
                if cand["id"] in chosen_ids:
                    continue
                trial = tuple(sorted([*best_combo[:pos], cand, *best_combo[pos + 1:]], key=lambda x: x["id"]))
                if not feasible(trial, constraints):
                    continue
                trial_row = _tie_break(trial, constraints)
                if trial_row[0] > best_row[0]:
                    chosen_ids.remove(best_combo[pos]["id"])
                    chosen_ids.add(cand["id"])
                    best_combo = list(trial)
                    best_row = trial_row
                    improved = True
                    break
    return best_row[1], best_row[2], best_row[3], best_row[4]


def select(data):
    constraints, desired = validate(data)
    redlines = [item for item in data["candidates"] if item.get("redline", False)]
    eligible = [item for item in data["candidates"] if not item.get("redline", False)]
    best = None
    selected_size = 0
    solver_mode = "exact_combinatorial"
    for size in range(min(desired, len(eligible)), 0, -1):
        if len(eligible) <= 60 and math.comb(len(eligible), size) <= EXACT_COMBO_LIMIT:
            options = []
            for combo in itertools.combinations(eligible, size):
                if feasible(combo, constraints):
                    options.append(_tie_break(combo, constraints))
            if options:
                _, combo, score, adjusted, penalty = max(options, key=lambda row: row[0])
                best = (combo, score, adjusted, penalty)
                selected_size = size
                solver_mode = "exact_combinatorial"
                break
        else:
            candidate_best = _beam_local_search(eligible, size, constraints)
            if candidate_best is not None:
                best = candidate_best
                selected_size = size
                solver_mode = "scalable_beam_local_search"
                break
    if best is None:
        raise ValueError("no feasible portfolio under the supplied constraints")

    combo, score, adjusted, penalty = best
    selected_ids = {item["id"] for item in combo}
    selected = []
    for item in combo:
        selected.append({
            **item,
            "confidence_adjusted_score": round(
                float(item["score"]) * CONFIDENCE[item.get("confidence", "medium")], 2
            ),
        })
    return {
        "desired_items": desired,
        "selected_count": selected_size,
        "exact_count_feasible": selected_size == desired,
        "solver_mode": solver_mode,
        "total_investment": round(sum(float(item["investment"]) for item in combo), 2),
        "total_operational_load": round(sum(float(item.get("operational_load", 0)) for item in combo), 2),
        "base_score_sum": round(sum(float(item["score"]) for item in combo), 2),
        "confidence_adjusted_score_sum": round(adjusted, 2),
        "concentration_penalty": round(penalty, 2),
        "portfolio_selection_utility": round(score, 2),
        "selected": selected,
        "excluded_redline": [{"id": item["id"], "name": item["name"]} for item in redlines],
        "eligible_not_selected": [
            {"id": item["id"], "name": item["name"]}
            for item in eligible if item["id"] not in selected_ids
        ],
        "note": "Portfolio utility is a selection aid, not a replacement for the 100-point base score.",
    }


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: portfolio_selector.py input.json")
    try:
        result = select(load_input(sys.argv[1]))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        raise SystemExit(str(error)) from error
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
