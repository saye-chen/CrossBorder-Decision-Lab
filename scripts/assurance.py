"""Offline review ingestion and external evidence gates. Never issue a release."""

from audit_execution import grade, WEIGHTS
from audit_codex_panel import blind_judgments, require
from run_starter import digest
from replay_audit import evaluate
from reconcile_reports import calculate, reconcile


def person(value):
    require(isinstance(value, str) and value.strip(), "named reviewer required")
    return value.strip().casefold()


def score_panel(rows, key, review, rubric, anchor, authors):
    require(
        authors
        and review.get("conflict_of_interest") == "none"
        and person(review["reviewer"]) not in {person(x) for x in authors},
        "conflicted reviewer",
    )
    require(
        digest(rubric) == anchor and set(rubric) == {r["case"] for r in rows},
        "rubric drift",
    )
    checked = blind_judgments(rows, key, review)
    scores = {}
    for record in review["records"]:
        cid = record["id"].split("-")[0]
        fields = rubric[cid]
        require(
            len(fields) == len(set(fields)) and set(fields) <= WEIGHTS.keys(),
            "invalid rubric",
        )
        scores[record["id"]] = grade(
            record["scores"], fields, record["critical_errors"]
        )
    return dict(
        scores=scores,
        review_hash=digest(review),
        count=len(checked),
        identity_verified=False,
        production_ready=False,
    )


def account_hash(meta, raw, ledger):
    import hashlib

    return digest(
        [meta, {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()}, ledger]
    )


def accounts(meta, raw, ledger, owner, review):
    require(
        meta["source_class"] == "authorized_first_party"
        and ledger is not None
        and all(
            isinstance(meta.get(k), str) and meta[k].strip()
            for k in ("authorization_ref", "deidentification_ref")
        ),
        "authorized source and ledger required",
    )
    require(
        person(review["reviewer"]) != person(owner)
        and review["conflict_of_interest"] == "none",
        "independent accountant required",
    )
    require(review["source_hash"] == account_hash(meta, raw, ledger), "source mismatch")
    checked = reconcile(meta, raw, ledger)
    require(checked["mature"] and checked["audit"], "unsettled")
    result = calculate(meta, checked)
    require(
        review["controls"] == checked["totals"]
        and review["contribution"] == str(result["metrics"]["ad_contribution_profit"]),
        "independent totals mismatch",
    )
    return dict(
        status="review_required",
        review_hash=digest(review),
        authorization_verified=False,
        production_ready=False,
    )


def historical(frozen, outcome, anchor, action):
    data = frozen["prediction"]
    require(data["source_class"] == "authorized_historical", "synthetic")
    require(
        all(
            action[k] == data[k]
            for k in ("case_id", "object_id", "input_hash", "authorization_ref")
        )
        and action["freeze_hash"] == anchor,
        "wrong decision",
    )
    from replay_audit import timepoint

    require(
        timepoint(data["evidence_cutoff"])
        <= timepoint(action["executed_at"])
        < timepoint(data["horizon"]),
        "execution window",
    )
    require(
        person(action["operator"]) != person(outcome["reviewer"]),
        "operator self review",
    )
    for k in ("decision", "execution_ref", "approval_ref"):
        require(
            isinstance(action[k], str) and action[k].strip(), "missing action evidence"
        )
    return dict(evaluate(frozen, outcome, anchor), action_hash=digest(action))
