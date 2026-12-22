import base64, copy, json, math, os, sys, unittest
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch
import professional_review as professional
from execution_benchmark import build
from execute_case import receipt, replay
from professional_review import inventory, coverage, review, packet


class Professional(unittest.TestCase):
    def test_splits_and_veto(self):
        from audit_execution import grade

        with self.assertRaises(ValueError):
            grade({"method": 15}, ["method", "data"], 0)
        self.assertTrue(grade({"method": 15}, ["method"], 1)["veto"])
        body = packet(["PPFC"])["PPFC"].split("\n", 2)[2]
        lines = body.splitlines(keepends=True)
        ev = [
            dict(
                type="item.completed",
                item=dict(
                    type="command_execution",
                    id=str(i),
                    command="sed",
                    exit_code=0,
                    aggregated_output="".join(chunk),
                ),
            )
            for i, chunk in enumerate([lines[:3], lines[3:]])
        ]
        self.assertIn("PPFC", coverage(ev, ["PPFC"])["full"])
        self.assertNotIn("PPFC", coverage(ev[::-1], ["PPFC"])["full"])

    def test_numbers(self):
        cases = build()
        self.assertEqual(len(cases), 20)
        for k, x in cases.items():
            with self.subTest(k=k):
                case = x["case"]
                if not x["anchor"]:
                    with self.assertRaises(ValueError):
                        receipt(case)
                    continue
                r = receipt(case)
                for key, v in x["anchor"].items():
                    value = r["result"]
                    for part in key.split("."):
                        value = value[part]
                    if isinstance(v, str):
                        self.assertEqual(value, v)
                    else:
                        self.assertAlmostEqual(value, v)
                self.assertTrue(replay(case, r))
                r["result"] = {}
                self.assertFalse(replay(case, r))

    def test_sources(self):
        self.assertEqual(len(inventory()), 16)
        for c in inventory():
            self.assertIn(c, packet([c]))
        with self.assertRaises(ValueError):
            packet(["../"])

    def test_evidence(self):
        owners = ["AAMO", "PPFC"]
        data = packet(owners)

        def check(body):
            return coverage(
                [
                    dict(
                        type="item.completed",
                        item=dict(
                            type="command_execution",
                            id="1",
                            exit_code=0,
                            command="cat */references/*",
                            aggregated_output=body,
                        ),
                    )
                ],
                owners,
            )

        full = "\n".join(data.values())
        obs = check(full)
        self.assertFalse(obs["missing"])
        self.assertTrue(check(full + "\nNo such file")["missing"])
        self.assertTrue(check(full[:300])["missing"])
        results = {
            c: dict(
                scope="S",
                material=obs["full"][c]["content"],
                conclusion="hold",
                constraint="cash",
                evidence="ledger",
                version="1",
                recovery="review",
                state="verified",
                conflict=False,
            )
            for c in owners
        }
        self.assertEqual(review(owners, "S", obs, results)["status"], "review_required")
        for patch in [
            dict(scope="T"),
            dict(conflict=True),
            dict(version=""),
            dict(state="pending"),
        ]:
            self.assertEqual(
                review(
                    owners, "S", obs, dict(results, AAMO=dict(results["AAMO"], **patch))
                )["status"],
                "blocked",
            )
        self.assertEqual(review(owners, "S", obs, {})["status"], "blocked")


class CoordinationReview(unittest.TestCase):
    now = "2026-08-11T00:00:00Z"

    @staticmethod
    def material_events(include_workflow=True):
        body = "\n\n".join(packet(["COPO"]).values())
        if include_workflow:
            body += "\n\n" + professional.chapter("COPO")
        return [
            dict(
                type="item.completed",
                item=dict(
                    type="command_execution",
                    command="read COPO materials",
                    id="test-r14-read",
                    exit_code=0,
                    aggregated_output=body,
                ),
            )
        ]

    def test_materials_only_does_not_assert_upstream_attestation(self):
        result = professional.coordination_review(self.material_events())
        self.assertTrue(result["material_observed"])
        self.assertFalse(result["model_read_verified"])
        self.assertFalse(result["upstream_verified"])
        self.assertEqual(result["issues"], ["upstream_proof_missing"])
        self.assertEqual(result["status"], "blocked")
        for events in ([], self.material_events(False)):
            missing = professional.coordination_review(events, {"signed":True})
            self.assertIn("copo_material_or_workflow_incomplete", missing["issues"])
            self.assertEqual(missing["stage_order"], [])
        result = professional.coordination_review(
            self.material_events(), {"signed":True}, scope_ref="S1", cycle_id="C1", now=self.now
        )
        self.assertEqual(result["issues"], ["upstream_proof_invalid_or_unbound"])

    def signed_fixture(self):
        # Functional signing/verification only; in-memory synthetic authority,
        # not the real signer and never written to the repository.
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        copo = professional._coordination_kernel()
        fixture = copo.ROOT / "tests/test_copo.py"
        spec = spec_from_file_location("_r14_standard_fixture", fixture)
        module = module_from_spec(spec)
        with patch.object(sys, "path", sys.path[:]):
            spec.loader.exec_module(module)
        scope = module.scope_fixture()
        scope["data_quality"]["conflicts"] = ["synthetic-source-dispute"]
        route = copo.route_scenario("sales_decline", "S1")
        route["governance"] = copo.governance_metadata("D14", "draft", self.now, "route")
        owners = route["required_owners"] + ["F01"]
        conclusions = {
            owner: dict(conclusion_ref=f"LIMIT-{owner}", summary="synthetic review", claims={})
            for owner in owners
        }
        conclusions["D06"]["claims"]["spend_cap_USD_for_S1"] = 100
        conclusions["D09"]["claims"]["spend_cap_USD_for_S1"] = 150
        reference = professional.coordination_reference(scope, route, conclusions)
        receipts = []
        for owner in owners:
            receipt = module.receipt(owner)
            receipt["request_ref"] = reference
            receipt["accepted_fields"] = [conclusions[owner]["conclusion_ref"]]
            packet_hash = copo.canonical_hash(copo.receipt_signed_payload(receipt))
            receipt["packet_hash"] = receipt["governance"]["content_hash"] = packet_hash
            receipts.append(receipt)
        ledger = {
            key: value for key, value in module.LEDGER.items()
            if key not in ("signature", "ledger_hash", "entries")
        }
        ledger["key_id"] = "r14_test_only"
        ledger["entries"] = [
            {key: row[key] for key in ("owner", "owner_authority", "packet_version", "packet_hash", "expires_at")}
            for row in receipts
        ]
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        encoded = json.dumps(ledger, sort_keys=True, separators=(",", ":")).encode()
        ledger.update(
            ledger_hash=sha256(encoded).hexdigest(),
            signature=base64.b64encode(key.sign(encoded)).decode(),
        )
        trusted_config = dict(
            authority="ERDG",
            keys={ledger["key_id"]: dict(
                private_key_in_repository=False, public_key_base64=base64.b64encode(public).decode()
            )},
        )
        return copo, dict(
            scope=scope, route=route, conclusions=conclusions, receipts=receipts, trusted_ledger=ledger
        ), trusted_config, sha256(public).hexdigest()

    def test_scoped_signed_interoperability_only_returns_order_and_conflict_candidates(self):
        copo, proof, config, fingerprint = self.signed_fixture()
        reader = Path.read_text

        def source(path, *args, **kwargs):
            if path == copo.ROOT / "contracts/trusted-ledger-keys.json":
                return json.dumps(config)
            return reader(path, *args, **kwargs)

        def review(candidate, *, scope_ref="S1", cycle_id="C1", now=self.now):
            return professional.coordination_review(
                self.material_events(), candidate, scope_ref=scope_ref, cycle_id=cycle_id, now=now
            )

        with patch.object(Path, "read_text", source), patch.object(
            professional, "_coordination_kernel", return_value=copo
        ), patch.dict(os.environ, ERDG_TRUSTED_KEY_FINGERPRINT=fingerprint):
            result = review(proof)
            self.assertEqual(result["status"], "review_required", result)
            self.assertTrue(result["upstream_verified"])
            self.assertFalse(result["external_write"])
            self.assertFalse(result["production_ready"])
            self.assertNotIn("owner_action_refs", result)
            self.assertNotIn("posture", result)
            self.assertEqual(result["declared_scope_conflicts"], ["synthetic-source-dispute"])
            stages = result["stage_order"]
            for owner in ("D06", "D08", "D09"):
                self.assertLess(stages.index(owner), stages.index("F01"))
            self.assertEqual(result["conflicts"],
                             [dict(claim_ref="spend_cap_USD_for_S1", conclusion_refs=["LIMIT-D06","LIMIT-D09"],
                                   state="potential_conflict")])
            self.assertEqual(review(proof, scope_ref=None)["issues"], ["independent_scope_and_cycle_required"])
            self.assertEqual(review(proof, cycle_id="other")["status"], "blocked")
            self.assertEqual(review(proof, now="2026-08-20T00:00:00Z")["status"], "blocked")
            for change in ("conclusion", "receipt", "signature", "route", "scope"):
                bad = copy.deepcopy(proof)
                if change == "conclusion":
                    bad["conclusions"]["D06"]["claims"]["spend_cap_USD_for_S1"] = 150
                elif change == "receipt":
                    bad["receipts"].pop()
                elif change == "signature":
                    bad["trusted_ledger"]["signature"] = "A" * 88
                elif change == "route":
                    bad["route"]["dependencies"]["F01"] = []
                else:
                    bad["scope"]["object"]["object_version"] = "changed"
                with self.subTest(change=change):
                    blocked = review(bad)
                    self.assertEqual(blocked["status"], "blocked", blocked)
                    self.assertFalse(blocked["upstream_verified"])
                    self.assertEqual(blocked["stage_order"], [])


if __name__ == "__main__":
    unittest.main()
