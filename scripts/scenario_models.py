"""Read-only scenario extensions. No hedge designation or causal approval."""

from datetime import date
from decimal import Decimal
from math import fsum
from statistics import variance
from ledger_evidence import check, integer, positive_rate, round_unit


def payable(d):
    """Single maturity matched forward. Undiscounted sensitivity, not fair value."""
    check(
        set(d)
        == set(
            "currency as_of maturity principal_minor covered_minor book_rate spot_rate forward_rate stress_rates".split()
        ),
        "exposure fields",
    )
    check(
        d["currency"] in ("CNY", "EUR", "GBP")
        and date.fromisoformat(d["as_of"]) <= date.fromisoformat(d["maturity"]),
        "payable window",
    )
    total, covered = map(integer, (d["principal_minor"], d["covered_minor"]))
    check(0 <= covered <= total and total > 0, "overhedged or empty")
    book, spot, forward = (
        positive_rate(d[k]) for k in ("book_rate", "spot_rate", "forward_rate")
    )
    rates = d["stress_rates"]
    check(isinstance(rates, list) and 1 <= len(rates) <= 50, "stress curve")

    def cents(amount, rate):
        return round_unit(Decimal(amount) / rate)

    locked = cents(covered, forward)
    rows = []
    for r in rates:
        rate = positive_rate(r)
        floating = cents(total - covered, rate)
        naked = cents(total, rate)
        rows.append(
            dict(
                unhedged=naked,
                residual=floating,
                payment=locked + floating,
                saving=naked - locked - floating,
            )
        )
    return dict(
        book=cents(total, book),
        spot=cents(total, spot),
        remeasurement_loss=cents(total, spot) - cents(total, book),
        locked=locked,
        scenarios=rows,
        peak=max(r["payment"] for r in rows),
    )


def cluster(d):
    """Unweighted cluster estimand. Independent parallel assignment, complete follow-up."""
    check(
        set(d) == {"randomized", "no_loss", "independent", "arms", "comparisons"}
        and all(d[k] is True for k in ("randomized", "no_loss", "independent")),
        "design not verified",
    )
    m = integer(d["comparisons"])
    check(
        1 <= m <= 1000
        and isinstance(d["arms"], dict)
        and set(d["arms"]) == {"treated", "control"},
        "family",
    )
    seen, means, parts = set(), [], []
    for group in ("control", "treated"):
        rows = d["arms"][group]
        check(
            isinstance(rows, list) and len(rows) >= 30,
            "too few clusters for large-sample screen",
        )
        values = []
        for row in rows:
            check(
                isinstance(row, dict) and set(row) == {"id", "n", "events"},
                "cluster schema",
            )
            key = row["id"]
            check(
                isinstance(key, str) and key and key.strip() == key and key not in seen,
                "cluster reuse",
            )
            seen.add(key)
            y, n = integer(row["events"]), integer(row["n"])
            check(n > 0 and 0 <= y <= n, "cluster counts")
            values.append(y / n)
        means.append(fsum(values) / len(values))
        parts.append(variance(values) / len(values))
    check(sum(parts) > 0, "degenerate variance")
    from statistics import NormalDist

    delta = means[1] - means[0]
    half = NormalDist().inv_cdf(1 - 0.025 / m) * sum(parts) ** 0.5
    return dict(
        cluster_rates=means,
        difference=delta,
        variance=sum(parts),
        bonferroni95=[delta - half, delta + half],
        comparisons=m,
    )
