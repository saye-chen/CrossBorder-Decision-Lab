"""Standalone regression. Outputs are synthetic and never authorize action."""

import sys, os, json, csv, itertools, subprocess, copy, math

if __name__ != "__main__":
    import unittest

    class BrookRegression(unittest.TestCase):
        def test_matrix(self):
            subprocess.run([sys.executable, __file__], check=True)

else:

    from pathlib import Path
    import tempfile
    from datetime import date, timedelta
    import joint_operations as ops

    R = Path(__file__).resolve().parents[1]
    temp = tempfile.TemporaryDirectory()
    W = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(temp.name)
    W.mkdir(exist_ok=True, parents=True)
    sys.path.insert(0, str(R / "scripts"))
    import test_joint_cross_domain_pipeline as j, cross_skill_continuity as cont
    from run_starter import run

    def load(pattern):
        p = next(R.glob(pattern))
        return j._load(str(p), p.stem, p.parent)

    prod = load("product-*/scripts/evaluate_product_models.py")
    qa = load("supplier*/scripts/advanced_quality_models.py")
    vid = load("video*/scripts/unit_economics.py")
    marketing = load("marketing*/scripts/campaign_economics.py")

    def save(name, o):
        (W / name).write_text(json.dumps(o, ensure_ascii=False, indent=2, default=str))

    def cli(p, inp, out, *args):
        subprocess.run(
            [
                sys.executable,
                str(next(R.glob(p))),
                "--input",
                str(W / inp),
                "--output",
                str(W / out),
                *args,
            ],
            check=True,
        )
        return json.loads((W / out).read_text())

    prices = []
    ret = []
    for b in range(2):
        save(
            f"prices{b}.json",
            [
                dict(
                    snapshot_at=f"2026-08-{i+1:02}T00:00:00Z",
                    product_id="Rival-Pet",
                    price=v,
                )
                for i, v in enumerate(
                    [89, 90, 89, 90, 89, 90, 89, 90, 89, 69 if b else 89]
                )
            ],
        )
        prices.append(
            cli(
                "competitive*/scripts/detect_changes.py",
                f"prices{b}.json",
                f"alerts{b}.json",
            )
        )
        with (W / f"customers{b}.csv").open("w") as f:
            f.write("customer_key,order_time\n")
            for i in range(1000):
                f.write(f"pet{i},2026-06-08T08:00:00Z\n")
                if i < (65 if b else 240):
                    f.write(f"pet{i},2026-07-18T08:00:00Z\n")
        ret.append(
            cli(
                "consumer*/scripts/analyze_cohort_retention.py",
                f"customers{b}.csv",
                f"cohort{b}.json",
                "--as-of",
                "2026-08-11T00:00:00Z",
            )[0]["cells"][1]["retention"]
        )
    ledger = json.loads(
        next(
            R.glob("cross-domain*/evaluations/fixtures/trusted-packet-ledger.json")
        ).read_text()
    )
    route = j.copo.route_scenario("scale_readiness", "S1")
    receipts = [j._signed_receipt(owner) for owner in route["required_owners"]]

    def qualify(gates, rr=receipts, f02="comparable", request="scale", rt=route):
        return j.copo.posture_qualification(
            rt,
            rr,
            gates,
            f02,
            request,
            cycle_id="C1",
            now="2026-08-11T00:00:00Z",
            trusted_ledger=ledger,
        )

    def starter(task, data):
        p = json.loads((R / f"examples/starter/{task}.json").read_text())
        p.update(
            case_id="SYNTHETIC-BROOK",
            object_id="Brook-R2",
            as_of_time="2026-08-11T00:00:00Z",
        )
        p["data"].update(data)
        out = run(task, p)
        if not out["metrics"]:
            raise ValueError(out)
        return out["metrics"]

    def design(unit="mm", delta="0.1"):
        return prod.tolerance_stack(
            dict(
                contributors=[
                    dict(id="pump", nominal="12", minus="0.1", plus="0.1", unit="mm"),
                    dict(id="seal", nominal="3", minus=delta, plus=delta, unit=unit),
                ],
                assembly_min="14.7",
                assembly_max="15.3",
            )
        )

    def campaign(q, price, ad, fixed, refund, basis=None):
        return marketing.calculate(
            dict(
                quantity=q,
                unit_price=price,
                merchant_discount=0,
                refunds=refund,
                tax=0,
                cogs=q * 30,
                fulfillment=q * 8,
                platform_fees=q * price * 0.15,
                service_cost=0,
                channel_cost=ad,
                offer_cost=0,
                campaign_fixed_cost=fixed,
                currency="USD",
                stress=dict(
                    volume_factor=0.75,
                    price_factor=0.95,
                    variable_cost_factor=1.1,
                    cost_basis=basis or {},
                ),
            )
        )

    def joint(case, results, gates, revision, previous=None):
        # Test-only authority in temporary storage, isolated from pinned pilot keys.
        from unittest.mock import patch
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        import base64, hashlib

        route = j.copo.route_scenario("scale_readiness", case)
        key = Ed25519PrivateKey.generate()
        pub = key.public_key().public_bytes_raw()
        ref = "joint:" + j.copo.canonical_hash(
            dict(
                version=1,
                scope=case,
                cycle="BROOK",
                revision=revision,
                previous=previous,
                route=route,
                requested="scale",
                gates=gates,
                f02="comparable",
                results=results,
                external_write=False,
            )
        )
        signed = copy.deepcopy(ledger)
        signed.update(
            scope_ref=case,
            cycle_id="BROOK",
            ledger_id=f"BROOK-{case}-{revision}",
            source_envelope_ref="ERDG-ENVELOPE-" + ref,
        )
        signed.pop("signature")
        signed.pop("ledger_hash")
        signed["key_id"] = "synthetic"
        rr = []
        for entry in signed["entries"]:
            r = j._signed_receipt(entry["owner"])
            r.update(
                scope_ref=case,
                cycle_id="BROOK",
                request_ref=ref,
                packet_version=revision,
            )
            entry["packet_version"] = revision
            entry["packet_hash"] = r["packet_hash"] = r["governance"][
                "content_hash"
            ] = j.copo.canonical_hash(j.copo.receipt_signed_payload(r))
            rr.append(r)
        payload = json.dumps(signed, sort_keys=True, separators=(",", ":")).encode()
        signed.update(
            ledger_hash=hashlib.sha256(payload).hexdigest(),
            signature=base64.b64encode(key.sign(payload)).decode(),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "schemas").symlink_to(
                j.copo.ROOT / "schemas", target_is_directory=True
            )
            (root / "contracts").mkdir()
            (root / "contracts/trusted-ledger-keys.json").write_text(
                json.dumps(
                    dict(
                        authority="ERDG",
                        keys=dict(
                            synthetic=dict(
                                private_key_in_repository=False,
                                public_key_base64=base64.b64encode(pub).decode(),
                            )
                        ),
                    )
                )
            )
            with patch.object(j.copo, "ROOT", root), patch.dict(
                os.environ, ERDG_TRUSTED_KEY_FINGERPRINT=hashlib.sha256(pub).hexdigest()
            ):

                def check(data):
                    return j.copo.qualify_joint_results(
                        route,
                        rr,
                        gates,
                        "comparable",
                        "scale",
                        cycle_id="BROOK",
                        now="2026-08-11T00:00:00Z",
                        trusted_ledger=signed,
                        results=data,
                        revision=revision,
                        previous=previous,
                    )

                outcome = check(results)
                try:
                    check(dict(results, D13={"stale": True}))
                except j.copo.CopoError as e:
                    assert e.code == j.copo.ERRORS["hash"]
                else:
                    raise AssertionError("stale receipt")
        return outcome

    def one(bits):
        cut, defect, viral, delay, fx, cert, churn = bits
        price = 69 if prices[cut]["alerts"] else 89
        q = 500
        returns = 90 if defect else 20
        c = j.capm_funnel.calculate(
            dict(
                target_deliveries=24 if viral else 8,
                stages=[
                    dict(name="reply", rate=0.3),
                    dict(name="sample", rate=0.5),
                    dict(name="post", rate=0.4),
                ],
                sample_stage_name="sample",
                unit_sample_landed_cost=30,
                viral_hit_rate=0.15,
                viral_peak_daily_units=12,
                content_half_life_days=4,
                horizon_days=14,
            )
        )
        pulse = c["sample_burn_and_pulse"]
        samples = pulse["sample_units_required"]
        stock = starter(
            "replenishment",
            dict(
                opening_available=415 - samples,
                current_inventory_position=415 - samples,
                order_date="2026-08-11",
                expected_protection_demand=190,
                target_demand_quantile=225,
                target_inventory_position=700,
                case_pack=20,
                moq=100,
                **{
                    k: 800
                    for k in [
                        "supplier_capacity",
                        "cash_capacity_units",
                        "warehouse_capacity_units",
                        "lifecycle_cap",
                        "shelf_life_cap",
                    ]
                },
                timeline=[
                    dict(
                        period="D" + str(i + 1),
                        demand=15
                        + math.ceil(
                            pulse["daily_proposed_demand_pulse"][i] if i < 14 else 0
                        ),
                        reservation=0,
                        expected_loss=0,
                        protection_floor=35,
                        eligible_arrival=180 if i == (19 if delay else 11) else 0,
                        receipt_verified=True,
                        receipt_type="existing_inbound",
                        receipt_ref="PO77",
                        sellable_date="2026-08-30" if delay else "2026-08-22",
                    )
                    for i in range(21)
                ],
            ),
        )
        qty = stock["final_order_qty"]
        fixed = 1800 + samples * 30
        ad = 6500
        a = j.aamo_profit.restate(
            [
                dict(
                    order_id=f"P{i}",
                    currency="USD",
                    maturity="mature",
                    gross_revenue=price,
                    refund=price if i < returns else 0,
                    cogs=30,
                    fulfillment=8,
                    platform_fee=price * 0.15,
                    ad_spend=ad / q,
                )
                for i in range(q)
            ]
        )
        m = campaign(q, price, ad, fixed, returns * price)
        assert (
            abs(a["ad_contribution_profit"] - fixed - m["campaign_contribution"])
            < 0.001
        )
        v = vid.compute_unit_economics(
            vid.build_parser().parse_args(
                f"--price {price} --product 30 --fulfillment 8 --commission-rate 0.15 --return-rate {returns/q} --return-loss-rate 1 --cpa 13 --content-cost {fixed} --orders 500".split()
            )
        )
        d = starter(
            "product-test",
            dict(
                price=price,
                fixed_costs=dict(samples=samples * 30, creative=1800, test_ads=ad),
                variable_costs=dict(product=30, logistics=8, packaging=0, other=0),
                rates=dict(
                    platform_commission=0.15,
                    creator_commission=0,
                    payment=0,
                    return_loss=returns / q,
                ),
            ),
        )
        f = j.ppfc_fx.calculate(
            dict(
                reporting_currency="USD",
                opening_cash="22000",
                fx_rates={
                    "CNY": dict(
                        transaction_rate="0.14",
                        settlement_rate="0.17" if fx else "0.14",
                        psp_spread_rate="0.002",
                    )
                },
                reserve_policy=dict(reserve_rate="0.2", hold_days=14),
                cash_flows=[
                    dict(
                        flow_id="PO",
                        occurred_at="2026-08-12T00:00:00Z",
                        currency="CNY",
                        direction="outflow",
                        amount=str(qty * 210),
                    ),
                    dict(
                        flow_id="ads",
                        occurred_at="2026-08-11T00:00:00Z",
                        currency="USD",
                        direction="outflow",
                        amount=str(fixed + ad),
                    ),
                    dict(
                        flow_id="payout",
                        occurred_at="2026-08-18T00:00:00Z",
                        currency="USD",
                        direction="inflow",
                        amount=str(a["mature_net_revenue"] - q * price * 0.15),
                    ),
                ],
            )
        )
        t = design(delta="0.35" if defect else "0.1")
        s = qa.western_electric(
            dict(
                center=15,
                sigma=0.05,
                values=[
                    15.01,
                    14.99,
                    15,
                    15.02,
                    14.98,
                    15,
                    15.01,
                    15.19 if defect else 15.02,
                ],
            )
        )
        l = j.ltma_domains.screen_compliance_matrix(
            dict(
                jurisdiction="US",
                as_of_date="2026-08-11",
                product_attributes=["wireless_rf"],
                held_certifications=[] if cert else ["FCC_ID_or_SDoC"],
                marketing_copy="Wireless pet fountain",
            )
        )
        pl = j.plco_variant.evaluate(
            dict(
                product_identity="BROOK",
                variants=[
                    dict(
                        variant_id=k,
                        product_identity="BROOK",
                        attributes={"color": color},
                        inventory=n,
                        variant_role=role,
                        unit_contribution=unit,
                    )
                    for k, color, n, role, unit in [
                        (
                            "R2",
                            "blue",
                            max(
                                0,
                                min(
                                    x["projected_available"] for x in stock["timeline"]
                                ),
                            ),
                            "hero_traffic",
                            a["ad_contribution_profit"] / q,
                        ),
                        ("R3", "white", 150, "core_profit", 18),
                    ]
                ],
            )
        )
        gates = dict(
            capital=(d["break_even_units"] or 99999) <= q,
            marginal_economics_cash=m["campaign_contribution"] > 0
            and float(f["minimum_cash"]) >= 0,
            supply_quality=s["stable"] and t["status"] != "blocked",
            inventory_fulfillment=not stock["first_break"],
            market_access_claim=not l["missing_certifications"],
            market_service_absorption=ret[churn] >= 0.15,
        )
        g = {k: "passed" if x else "blocked" for k, x in gates.items()}
        assert set(g) == set(route["gates"])
        case = "".join(map(str, bits))
        record = {
            f"D{i:02d}": x
            for i, x in enumerate(
                [d, prices[cut], t, s, l, f, stock, pl, a, c, v, m, ret[churn]], 1
            )
        }
        bridge = ops.reconcile(record)
        g["market_access_claim"] = ops.screen(l["status"])
        if m["action_limit"] != "proceed":
            g["marginal_economics_cash"] = "blocked"
        if pl["status"] != "pass":
            g["inventory_fulfillment"] = "blocked"
        r = joint(case, record, g, 1)
        assert r["status"] == "blocked" and not r["external_write"]
        record["D14"] = r
        first = ops.handoffs(record, case, "BROOK", 1)
        options = []
        plans = {}
        for name, paid, budget in [
            ("base", 6, 6500),
            ("half", 3, 3250),
            ("organic_creator", 0, 0),
        ]:
            rows = [
                dict(
                    date=str(date(2026, 8, 11) + timedelta(days=i)),
                    organic=9,
                    paid=paid,
                    creator=(
                        math.ceil(pulse["daily_proposed_demand_pulse"][i])
                        if i < 14
                        else 0
                    ),
                    overlap=0,
                    arrival=180 if i == (19 if delay else 11) else 0,
                )
                for i in range(21)
            ]
            plan = ops.project(
                rows, 415, samples, price, returns / q, not gates["supply_quality"]
            )
            plans[name] = plan
            shipped = plan["shipped"]
            assert shipped + plan["closing"] + samples + plan["held"] == 595
            assert shipped + plan["lost"] == sum(x["demand"] for x in plan["daily"])
            if name == "base":
                assert (
                    plan["lost"]
                    == max(0, -min(x["projected_available"] for x in stock["timeline"]))
                    if not defect
                    else plan["held"] == 180
                )
            future = campaign(
                shipped,
                price,
                budget,
                fixed,
                shipped * returns / q * price,
                dict(channel_cost="fixed", refunds="revenue", platform_fees="revenue"),
            )
            projection = starter(
                "product-test",
                dict(
                    price=price,
                    fixed_costs=dict(
                        samples=samples * 30, creative=1800, test_ads=budget
                    ),
                    variable_costs=dict(product=30, logistics=8, packaging=0, other=0),
                    rates=dict(
                        platform_commission=0.15,
                        creator_commission=0,
                        payment=0,
                        return_loss=returns / q,
                    ),
                ),
            )
            constraints = dict(
                stock=plan["minimum_available"] >= 35,
                quality=gates["supply_quality"],
                cash=float(f["minimum_cash"]) + ad - budget >= 0,
                profit=future["action_limit"] == "proceed",
                capital=(projection["break_even_units"] or 99999) <= shipped,
                retention=gates["market_service_absorption"],
            )
            options.append(
                dict(
                    name=name,
                    profit=round(future["campaign_contribution"], 2),
                    stress_profit=round(future["stress"]["campaign_contribution"], 2),
                    cash_trough=round(float(f["minimum_cash"]) + ad - budget, 3),
                    expected_refunds=round(shipped * returns / q * price, 2),
                    break_even=projection["break_even_units"],
                    lost=plan["lost"],
                    constraints=[k for k, x in constraints.items() if not x],
                    gates=dict(access=g["market_access_claim"]),
                )
            )
        base = plans["base"]
        feedback = dict(record)
        feedback.pop("D14")
        feedback["D07"] = dict(stock, projection=base)
        feedback["D08"] = dict(
            pl, projected_status="fail" if base["minimum_available"] == 0 else "pass"
        )
        feedback["D12"] = dict(m, projected=options[0])
        feedback["D13"] = dict(
            retention=ret[churn],
            six_month_value=ops.lifetime(
                m["campaign_contribution"] / q, ret[churn], 6, 0.01, 6
            ),
        )
        next_g = dict(g)
        if base["minimum_available"] < 35:
            next_g["inventory_fulfillment"] = "blocked"
        if "profit" in options[0]["constraints"]:
            next_g["marginal_economics_cash"] = "blocked"
        if "capital" in options[0]["constraints"]:
            next_g["capital"] = "blocked"
        feedback["D14"] = joint(case, feedback, next_g, 2, r["request_ref"])
        second = ops.handoffs(feedback, case, "BROOK", 2, first)
        comparison = ops.compare(options)
        assert (
            comparison["review_candidate"] is None
            and feedback["D14"]["status"] == "blocked"
        )
        save(
            case + ".json",
            dict(
                results=record,
                gates=g,
                bridge=bridge,
                plans=plans,
                comparison=comparison,
                feedback=feedback,
                feedback_gates=next_g,
                revisions=[first, second],
                synthetic=True,
            ),
        )
        return [
            case,
            price,
            samples,
            qty,
            stock["first_break"]["period"] if stock["first_break"] else "-",
            pl["status"],
            l["status"],
            f["minimum_cash"],
            a["ad_contribution_profit"],
            m["campaign_contribution"],
            m["action_limit"],
            ret[churn],
            r["status"],
            ",".join(r.get("blocked_gates", [])),
            base["shipped"],
            base["lost"],
            base["lost_gross"],
            base["held"],
            options[0]["profit"],
            comparison["operational_best"],
            feedback["D13"]["six_month_value"],
        ]

    with (W / "matrix.csv").open("w") as file:
        writer = csv.writer(file)
        writer.writerow(
            "case price samples qty gap page access min_cash ad_profit campaign_profit marketing retention posture blocked shipped lost lost_gross held forecast_profit best_if_cleared six_month_value".split()
        )
        for bits in itertools.product([0, 1], repeat=7):
            writer.writerow(one(bits))
    g = dict.fromkeys(route["gates"], "passed")

    def reject(fn):
        try:
            fn()
        except (j.copo.CopoError, prod.ModelError) as e:
            return str(e)
        raise AssertionError("unsafe acceptance")

    tests = {
        "missing_owner": qualify(g, receipts[:-1]),
        "missing_gate": qualify({}),
        "noncomparable": qualify(g, f02="not_comparable"),
        "invalid_request": reject(lambda: qualify(g, request="undefined")),
        "review_pending": qualify(dict(g, market_access_claim="review_required")),
    }
    bad = copy.deepcopy(route)
    bad["gates"].remove("market_access_claim")
    try:
        j.copo.validate_canonical_route(bad)
    except Exception as e:
        tests["route_validator"] = str(e)
    tests["direct_qualification"] = reject(
        lambda: qualify(dict(g, market_access_claim="blocked"), rt=bad)
    )
    tests["unit_mixed"] = reject(lambda: design("cm"))
    tests["weak_redline"] = cont.adjudicate(
        [
            dict(
                id="r",
                redline=True,
                object_match=True,
                current=True,
                reproducible=False,
            ),
            dict(id="a", object_match=True, current=True, reproducible=True),
        ]
    )
    tests["three_way"] = cont.adjudicate(
        [
            dict(id=str(i), value=v, object_match=True, current=True, reproducible=True)
            for i, v in enumerate([2, 2, 8])
        ]
    )
    tests["failure_chain"] = cont.partial_failure(
        ["D04"],
        [
            dict(id="D07", depends_on=["D04"], state="validated"),
            dict(id="D09", depends_on=["D07"], state="validated"),
        ],
    )
    tests["full_closure"] = j.copo.impact_closure(
        {"D04"}, {"D04": ["D07"], "D07": ["D09"]}
    )
    tests["breakeven"] = campaign(100, 80, 500, 1000, 0)
    tests["tz"] = []
    for i, stamp in enumerate(["2026-07-31T23:30:00-07:00", "2026-08-01T06:30:00Z"]):
        (W / "tz.csv").write_text(
            "customer_key,order_time\na,2026-06-15T00:00:00Z\na," + stamp + "\n"
        )
        tests["tz"].append(
            cli(
                "consumer*/scripts/analyze_cohort_retention.py",
                "tz.csv",
                f"tz{i}.json",
                "--as-of",
                "2026-08-11T00:00:00Z",
            )[0]["cells"][1]
        )
    save("probes.json", tests)
    save("route.json", route)
    for k, v in tests.items():
        print(k, str(v)[:140])

    assert tests["weak_redline"]["state"] == "blocked"
    assert tests["three_way"]["state"] == "inconclusive"
    assert tests["failure_chain"]["affected"] == ["D07", "D09"]
    assert tests["tz"][0] == tests["tz"][1] and tests["tz"][0]["retention"] == 0
    assert math.isclose(
        tests["breakeven"]["break_even_volume_factor_under_stress_costs"], 1000 / 1550
    )
    assert tests["missing_owner"]["status"] == "inconclusive"
    for k in ["missing_gate", "noncomparable", "review_pending"]:
        assert tests[k]["status"] == "blocked"
    assert (
        campaign(100, 20, 500, 1000, 0)["break_even_volume_factor_under_stress_costs"]
        is None
    )
    assert ops.demand(9, 6, 8, 5) == 18
    assert ops.lifetime(0, None, 6, 0.01, 6) is None
    assert (
        ops.compare(
            [
                dict(
                    name="ok",
                    constraints=[],
                    gates={"access": "passed"},
                    profit=2,
                    lost=0,
                ),
                dict(
                    name="bad",
                    constraints=["cash"],
                    gates={"access": "passed"},
                    profit=20,
                    lost=0,
                ),
            ]
        )["review_candidate"]
        == "ok"
    )

    assert math.isclose(
        campaign(100, 80, 0, 1000, 0)["break_even_volume_factor_under_stress_costs"],
        1000 / 2100,
    )
    assert math.isclose(
        campaign(100, 80, 500, 1000, 0, {"channel_cost": "fixed"})[
            "break_even_volume_factor_under_stress_costs"
        ],
        1500 / 2100,
    )
    assert math.isclose(tests["breakeven"]["stress"]["campaign_contribution"], 162.5)
    assert (
        "market_access_claim" in j.copo.route_scenario("scale_readiness", "S1")["gates"]
    )
    reject(
        lambda: j.copo.build_coordination_plan(
            bad,
            [],
            [],
            cycle_id="C1",
            now="2026-08-11T00:00:00Z",
            trusted_ledger=ledger,
        )
    )
    reject(
        lambda: j.copo.optional_failure_status(
            bad, [], cycle_id="C1", now="2026-08-11T00:00:00Z", trusted_ledger=ledger
        )
    )
    reject(lambda: prod.packaging({"weight_unit": "lb"}))
    assert (
        cli(
            "consumer*/scripts/analyze_cohort_retention.py",
            "tz.csv",
            "pacific.json",
            "--as-of",
            "2026-08-11T00:00:00Z",
            "--business-timezone",
            "America/Los_Angeles",
        )[0]["cells"][1]["retention"]
        == 1
    )
    sample = json.loads((W / "0000000.json").read_text())["results"]
    sample["D09"]["ad_spend"] += 1
    try:
        ops.reconcile(sample)
    except ValueError:
        pass
    else:
        raise AssertionError("cost mismatch")
    print("BROOK 128 x 2 PASS")
