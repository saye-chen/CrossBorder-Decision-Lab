#!/usr/bin/env python3
from plco_common import fail, integer, run_cli

def evaluate(data):
    variants=data.get("variants",[]); seen=set(); issues=[]; total=0; role_counts={}
    for v in variants:
        vid=v.get("variant_id")
        if not vid or vid in seen: issues.append({"variant_id":vid,"issue":"missing_or_duplicate_id"})
        seen.add(vid); attrs=tuple(sorted(v.get("attributes",{}).items()))
        if not attrs: issues.append({"variant_id":vid,"issue":"missing_attributes"})
        inv=integer(v.get("inventory",0),f"{vid}.inventory"); total+=inv
        if v.get("product_identity")!=data.get("product_identity"): issues.append({"variant_id":vid,"issue":"different_product_identity"})
        role=v.get("variant_role")
        if role:
            role_counts[role]=role_counts.get(role,0)+1
            if role=="hero_traffic" and inv==0:
                issues.append({"variant_id":vid,"issue":"hero_variant_stockout_drag"})
        if "unit_contribution" in v and float(v["unit_contribution"])<0 and role not in {"hero_traffic","clearance"}:
            issues.append({"variant_id":vid,"issue":"unjustified_negative_margin_variant"})
    signatures=[tuple(sorted(v.get("attributes",{}).items())) for v in variants]
    if len(signatures)!=len(set(signatures)): issues.append({"issue":"indistinguishable_variants"})
    out={"status":"pass" if not issues else "fail","issues":issues,"variant_count":len(variants),"total_inventory":total}
    if role_counts:
        out["variant_roles"]=role_counts
    return out
if __name__ == "__main__": run_cli(evaluate,"PLCO-variant-1")
