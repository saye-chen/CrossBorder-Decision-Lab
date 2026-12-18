#!/usr/bin/env python3
import math
import random
import re
from datetime import date,timedelta
from common import main,n,num
def ceil_step(x,step): return math.ceil(max(0,x)/step)*step

def _quantile(xs, q):
    ys = sorted(xs)
    pos = (len(ys) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    return ys[lo] if lo == hi else ys[lo] + (ys[hi] - ys[lo]) * (pos - lo)

def joint_lead_time_demand(d):
    """Convolve empirical lead-time tail samples with daily demand distribution (fixed-seed MC)."""
    lt_samples = [num(x, "lead_time_samples", 0) for x in d.get("lead_time_samples", [])]
    demand_samples = [num(x, "daily_demand_samples", 0) for x in d.get("daily_demand_samples", [])]
    if len(lt_samples) < 3 or len(demand_samples) < 3:
        raise ValueError("joint convolution requires >= 3 lead_time_samples and >= 3 daily_demand_samples")
    service = num(d.get("target_service_level", 0.95), "target_service_level", 0)
    if not 0 < service < 1:
        raise ValueError("target_service_level must be in (0, 1)")
    correlation = num(d.get("peak_demand_correlation", 0.0), "peak_demand_correlation", 0)
    if not 0 <= correlation <= 1:
        raise ValueError("peak_demand_correlation must be in [0, 1]")
    draws = int(d.get("mc_draws", 4000))
    rng = random.Random(int(d.get("seed", 202607)))
    sorted_demand = sorted(demand_samples)
    sorted_lt = sorted(lt_samples)
    totals = []
    for _ in range(draws):
        lt = rng.choice(sorted_lt)
        lt_rank = sorted_lt.index(lt) / max(len(sorted_lt) - 1, 1)
        days = max(1, round(lt))
        total = 0.0
        for _day in range(days):
            if correlation > 0 and rng.random() < correlation:
                # Positive tail correlation: high lead-time regime draws from upper demand ranks.
                idx = min(len(sorted_demand) - 1, max(0, round(lt_rank * (len(sorted_demand) - 1))))
                total += sorted_demand[idx]
            else:
                total += rng.choice(sorted_demand)
        totals.append(total)
    expected = sum(totals) / len(totals)
    rop = _quantile(totals, service)
    return {
        "target_service_level": service,
        "joint_expected_demand": round(expected, 6),
        "joint_rop": round(rop, 6),
        "joint_safety_stock": round(max(0.0, rop - expected), 6),
        "joint_p50": round(_quantile(totals, 0.5), 6),
        "joint_p95": round(_quantile(totals, 0.95), 6),
        "peak_demand_correlation": correlation,
        "mc_draws": draws,
    }

def run(d):
    joint_meta=None
    if "lead_time_samples" in d and "daily_demand_samples" in d:
        joint_meta=joint_lead_time_demand(d)
        expected=joint_meta["joint_expected_demand"]
        quantile=joint_meta["joint_rop"]
        target_pos=n(d,"target_inventory_position",quantile)
    else:
        required={"expected_protection_demand","target_demand_quantile",
                  "target_inventory_position","current_inventory_position",
                  "opening_available"}
        missing=sorted(key for key in required if key not in d)
        if missing: raise ValueError(f"missing required inventory inputs: {', '.join(missing)}")
        expected=n(d,"expected_protection_demand");quantile=n(d,"target_demand_quantile")
        target_pos=n(d,"target_inventory_position")
    if "current_inventory_position" not in d or "opening_available" not in d:
        raise ValueError("current_inventory_position and opening_available are required")
    if quantile<expected: raise ValueError("target quantile must be >= expected demand")
    safety=quantile-expected;rop=quantile
    raw=target_pos-n(d,"current_inventory_position")
    step=n(d,"case_pack",1)
    minimum=n(d,"moq")
    if step <= 0 or (d.get("unit_mode","pieces") == "pieces" and
                     (int(step)!=step or int(minimum)!=minimum)):
        raise ValueError("positive pack and whole pieces required")
    qty=ceil_step(max(minimum,raw),step) if raw>0 else 0
    for k in ["supplier_capacity","cash_capacity_units","warehouse_capacity_units","lifecycle_cap","shelf_life_cap"]:
        if k in d: qty=min(qty,n(d,k))
    qty=math.floor(qty/step)*step if qty else 0
    if raw>0 and (qty<=0 or qty<minimum): raise ValueError("constraints make MOQ infeasible")
    raw_timeline=d.get("timeline")
    projected=[]
    if not isinstance(raw_timeline,list) or not raw_timeline:
        breaks=[]
        continuity="blocked_missing_timeline"
        decision="blocked"
    else:
        available=n(d,"opening_available")
        missing_floor=False
        for i,row in enumerate(raw_timeline):
            if "protection_floor" not in row:
                missing_floor=True
                break
            available+=n(row,"eligible_arrival")-n(row,"demand")-n(row,"reservation")-n(row,"expected_loss")
            floor=n(row,"protection_floor");projected.append({"period":row.get("period",i),"projected_available":round(available,6),"protection_floor":floor,"gap":round(available-floor,6)})
        breaks=[x for x in projected if x["gap"]<0]
        if missing_floor:
            continuity="blocked_missing_floor"
            decision="blocked"
        else:
            continuity="fail" if breaks else "pass"
            decision="blocked" if breaks else "pass"
    schedule=None
    if "order_date" in d:
        start=date.fromisoformat(d["order_date"])
        stages=[("supplier_confirmation_days","confirmed_date"),("production_days","production_complete_date"),("quality_release_days","latest_release_date"),("origin_handling_days","latest_ship_date"),("main_haul_days","main_haul_arrival_date"),("customs_days","customs_clear_date"),("inbound_days","warehouse_arrival_date"),("receiving_putaway_days","available_to_sell_date")]
        schedule={"order_date":start.isoformat()};cursor=start
        for key,label in stages:
            cursor+=timedelta(days=int(n(d,key)));schedule[label]=cursor.isoformat()
    if d.get("validate_calendar") and schedule and projected:
        labels=[str(row["period"]) for row in projected]
        first=re.fullmatch(r"(D|week-)([1-9][0-9]*)",labels[0])
        if first:
            prefix=first[1]
            days=1 if prefix=="D" else 7
            expected_labels=[prefix+str(i+1) for i in range(len(labels))]
        else:
            days=1
            expected_labels=[(start+timedelta(days=i)).isoformat() for i in range(len(labels))]
        if labels != expected_labels:
            raise ValueError("timeline must be consecutive from D1, week-1 or order date")
        horizon=(cursor-start).days
        if len(labels)*days < max(horizon+1,n(d,"protection_days")):
            raise ValueError("timeline shorter than protection horizon")
        seen=set()
        planned=0
        balance=n(d,"opening_available")
        unconfirmed=[]
        conservative_break=None
        for i,row in enumerate(raw_timeline):
            incoming=n(row,"eligible_arrival")
            if incoming:
                ref=row.get("receipt_ref")
                if ref:
                    if not isinstance(ref,str) or not ref.strip() or ref.strip() in seen:
                        raise ValueError("invalid or duplicate receipt")
                    seen.add(ref.strip())
                if not (ref and row.get("receipt_verified") is True and row.get("sellable_date")):
                    unconfirmed.append(labels[i])
                    incoming=0
                else:
                    available_on=date.fromisoformat(row["sellable_date"])
                    if not start+timedelta(days=i*days)<=available_on<start+timedelta(days=(i+1)*days):
                        raise ValueError("receipt date outside period")
                    if row.get("receipt_type")!="existing_inbound":
                        planned+=incoming
                    if row.get("receipt_type")!="existing_inbound" and (available_on<cursor or planned>qty):
                        raise ValueError("planned receipt ahead of schedule or above quantity")
            balance+=incoming-n(row,"demand")-n(row,"reservation")-n(row,"expected_loss")
            if balance<n(row,"protection_floor") and conservative_break is None:
                conservative_break=labels[i]
        schedule.update(unconfirmed_periods=unconfirmed,conservative_break=conservative_break)
        if unconfirmed and conservative_break:
            decision="blocked"
    out={"decision":decision,"safety_stock":round(safety,6),"reorder_point":round(rop,6),"raw_order_qty":round(max(0,raw),6),"final_order_qty":round(qty,6),"timeline":projected,"continuity":continuity,"first_break":breaks[0] if breaks else None,"schedule":schedule}
    if joint_meta is not None:
        out["joint_lead_time_demand"]=joint_meta
    return out
if __name__=="__main__":main(run)
