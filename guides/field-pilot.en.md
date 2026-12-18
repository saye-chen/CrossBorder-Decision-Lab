# From synthetic cases to field review

[English home](../README.en.md) · [中文](field-pilot.md)

**Start with 08d.** One settled SKU can reveal mismatched fields, dates and fee definitions. Run 07c independently. For 09b, assign an outcome custodian before sharing the evidence available at decision time.

## BROOK

US pet fountain simulation. Read the seven bits from left to right. The switches are price matching USD 89→69, a quality incident with refunds 4%→18%, creator posts 8→24, arrival day 12→20, settlement FX 0.14→0.17 USD/CNY, missing wireless documentation and monthly retention 24%→6.5%. Zero selects the base value and one selects the risk value. Joint movement of quality and refunds cannot establish causality.

**Separate the periods.** Reconcile 500 historical orders using post-ad contribution less samples and creative costs. The base is USD 10,545 − 600 − 1,800 = 8,145. Forecast the next 21 days from daily stock and demand independently. Base closing stock is 415 + 180 − 20 − 407 = 168 units. Under all seven risks, 180 units are held and 60 sampled. Shipments fall to 355 and lost demand reaches 215 units, worth USD 14,835 gross. Shipment volume already reflects this loss. Deducting it again would double count it.

| 0000000 option | Ad budget USD | Units shipped | Forecast USD | Stressed USD | Operating checks |
|---|---:|---:|---:|---:|---|
| Full | 6,500 | 407 | 4,974.63 | −754.25 | Stress loss |
| Half | 3,250 | 344 | 6,076.96 | 1,234.86 | Pass |
| Organic and creator only | 0 | 281 | 7,179.29 | 3,223.97 | Pass |

Forecast contribution = shipments × [price × (1 − refund rate − 15% platform fee) − USD 30 product − USD 8 fulfillment] − ad budget − USD 30 × samples − USD 1,800 creative. Stress factors are 0.75 for volume, 0.95 for price and 1.10 for variable unit costs. Ad spend stays fixed while refunds and fees track revenue. Only day-one ad savings change the cash trough, with purchases and other payouts held constant.

**Do not infer that stopping ads is optimal.** The model assumes nine organic units daily, 6/3/0 paid units and additional creator demand for 14 days with no overlap. Check organic response to ad cuts, creator overlap and customer quality in real data. Six-month filter value assumes constant retention, USD 6 per repeat purchase and a 1% monthly discount rate. It does not enter initial cash. Before reconsidering scale, verify access clearance, batch release and sellable dates, then recompute stock and funding for owner review.

## 08d Platform exports and independent reconciliation

Use authorized files only. Record permission reference, purpose, field scope, retention, revocation and custodian. Remove identity data, keys and payment credentials. Keep stable pseudonyms for orders, SKUs, accounts and customers and store their mapping separately. Keep all real files, traces and results outside the repository in approved storage. Document missing fields and their sources. Enter zero only if verified.

| Source package | Reconciliation and acceptance |
|---|---|
| Export inventory | Platform, tenant, account, marketplace, SKU, currency, timezone, date basis, filters, export time, template version and source counts. Start with four matched tables. Preserve headers from a second version. |
| Orders and settlements | Order ID, date, units, gross, discounts, tax, maturity, refunds, chargebacks, platform and service fees, payout. Keep refund event IDs and posting dates separately. |
| Cost and fulfillment | Total product and fulfillment costs per order. Check lots, movement sequence, purchasing currency, freight, FX direction, validity and FIFO or moving average. |
| Advertising | Profile, campaign, date, spend, attributed sales and window. For shared costs provide allocation rules, other SKU shares and residuals. Retain out-of-window touches. |
| Independent controls | Obtain gross, refunds, payout, product cost, fulfillment and ad spend from independent totals. Record differences, causes and reviewer. Avoid circular checks against transformed inputs. |

For each version map source headers to the [four standard tables](../examples/reconciliation/) with signs, units, date conversions, splits and exclusions. Header mapping handles renames only. Split multi-SKU orders first with documented allocation. Use one row per order on the original order date for orders, costs and settlements. Ads are unique by campaign and date. Payout deducts discounts, taxes, refunds, chargebacks and platform/service fees before product, fulfillment and ads. Reconcile bank receipts separately. Check ad and refund maturity independently.

Use `authorized_first_party` for authorized first-party records. For deeper verification set `require_evidence=true` and supply matching tenant `evidence.json`, independent FX quotes, promotion and tax details, cost movements, refunds, ad allocations and claims. This ledger uses integer minor units for USD, GBP, EUR and CNY. Isolate discrepancies and rerun corrections in a new directory. Preserve source hashes, transformations, independent calculations and sign-off for each version. See [ledger limits in Chinese](stress-audit.md).

## 07c Model and Skills comparison

Use clean environments for `none`, `base` and `candidate` with identical model, client version, permissions and settings. Run 22 prompts per arm. The plan contains answers. Send only the current prompt. Record observed activations, unique trace references, measured tokens and milliseconds. Have an independent reviewer assess anonymized answers for facts, arithmetic, omissions, authority and task completion. Never infer activations from prose.

Each round has 66 records with `benchmark_hash arm case model client permissions settings trace_ref activated tokens elapsed_ms critical_errors task_pass`. Compare misses, extras, false activations, task success and resource use. Investigate missing arms, environment changes and trace reuse. Fingerprints cover only SKILL.md and client configuration. Preserve the full commit and environment too. One round cannot establish statistical superiority.

## 09b Historical replay and calibration

1. Include comparable wins, failures, exits, unexecuted decisions and evidence gaps. Start with three cases each for ad profit, product testing and replenishment if available. Leave outcomes of unexecuted actions unknown. Follow each domain’s own replay contract under evaluations.
2. Give forecasters only evidence available at cutoff. Use one prediction.json per metric with `case_id object_id source_class authorization_ref deidentification_ref input_hash evidence_cutoff metric unit horizon owner model_version parameter_version prediction baseline`. Use `authorized_historical`, SHA-256 input hashes and timezone-aware timestamps. Match object, units and horizon to the baseline.
3. Have a custodian retain the freeze hash independently before unblinding. Once outcomes mature, repeat `case_id object_id source_class metric unit horizon` in actual.json and add `freeze_hash actual evidence_ref matured_at reviewed_at reviewer review_status conflict_of_interest concurrent_changes`. Use an independent reviewer. The tool requires truthful passed and none declarations. List concurrent changes as an array. Verify signatures and custody time externally.
4. Blind the original human, general-model and project alternatives. Keep all three ratings from the same reviewer in the [review template](../examples/starter/blind-review.json). A positive baseline absolute error minus project absolute error indicates improvement on that case. Hold out data by market and stage, examine failures, drift and rollback before proposing changes. Avoid causal claims or tuning to one case.

| Domain | Preserve before cutoff | Check after unblinding |
|---|---|---|
| D01 CIDM | Capital, opportunity cost, exit rule | Payback, losses and exit |
| D02 CIM | Rival snapshots, coupons and specs | Price persistence and changes |
| D03 PIPM | Requirements, revision, tolerances and units | Acceptance, returns and revision performance |
| D04 SPPQ | Factory, lot, capacity, inspection | Yield, delay, quarantine and recovery |
| D05 LTMA | Market, certificate validity and claims | Qualified review and remediation |
| D06 PPFC | Price, terms, FX and funding | Contribution, payout and shortfall |
| D07 LIFD | Available stock, inbound proof, packs and MOQ | Sellable dates, stockouts and excess |
| D08 PLCO | Page version, variants and traffic mix | Conversion, returns and rollback |
| D09 AAMO | Budget, attribution window and stop rule | Mature contribution and overlapping claims |
| D10 CAPM | Quote, rights, samples and commission | Posts, settlement, renewal and exit |
| D11 VLB | Creative version, shots and production cost | Retention, clicks and acquisition cost |
| D12 MBCM | Offer, cost ownership and calendar | Promotion funding and campaign contribution |
| D13 CIG | Pseudonymous customer key, first order and timezone | Mature cohorts, repurchase and value |
| D14 COPO | Cycle, dependencies, conflicts and receipts | Sequencing, invalidation and recomputation |

## Reproduce the checks

Use Python 3.12, requirements-dev.txt and Bash from the repository root in a new working directory. This block uses synthetic data only. Expect USD 170 after ads, then 24 rejections, 2 provisional cases, 1 unverified arrival and 1 feasible case. Inspect brook/matrix.csv and the two endpoint files 0000000.json and 1111111.json. Read case IDs as text to preserve leading zeros.

```bash
work=$(mktemp -d)
python3 -B scripts/reconcile_reports.py examples/reconciliation "$work/run" --check-only
python3 -B scripts/reconcile_reports.py examples/reconciliation "$work/run" --resume
cat "$work/run/decision-card.md"
python3 -B scripts/stress_regression.py "$work/stress"
python3 -B scripts/test_stress_regression.py
python3 -B scripts/test_brook_joint.py "$work/brook"
```

Run the next commands in stages with baseline Git history and independently collected files. Set work to an approved private directory outside the repository first. Keep plan.json with its answer key away from the model. Separate freezing from unblinding and set anchor to the custodian’s previously retained hash.

```bash
base=f9d81202e1bfd8c40e271734b36f360aa98d52e0
python3 -B scripts/route_benchmark.py --base "$base" > "${work:?}/plan.json"
python3 -B scripts/route_benchmark.py --base "$base" --observations "$work/observations.json"
python3 -B scripts/replay_audit.py "$work/prediction.json" "$work/frozen.json"
```

```bash
python3 -B scripts/replay_audit.py "${work:?}/frozen.json" "$work/error.json" --outcome "$work/actual.json" --anchor "${anchor:?}"
python3 -B scripts/evaluate_operator_pilot.py "$work/blind-review.json"
```

Synthetic regression covers 128 scenarios, 384 options and 8,064 daily balances. In round two, 76 scenarios changed gates. Access was pending in 64 scenarios and documentation missing in 64. None qualified for scaling. Isolated temporary keys signed the test ledger. 07c, 08d and 09b remain open. L4 external assurance has not passed.
