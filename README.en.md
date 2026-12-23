<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/cover.en.svg"><img src="guides/assets/decision-lab.en.svg" alt="CrossBorder Decision Lab · Decision support for cross-border commerce"></picture>

[中文首页](README.md) · [Quick start](#how-to-use) · [BROOK](#brook-scenario) · [Architecture](#system-architecture) · [Skills](#professional-capabilities) · [Validation](#current-capabilities) · [Rules](RULES.md)

> A competitor cuts prices, refunds rise and deliveries slip. Can you still scale ads? Trace the margin, inventory and market access checks behind the answer across 14 domains.
>
> **Controlled pilot** · Calculations and review only. Production automation, high-stakes use and external writes remain disabled.
## Start with one operating task
| Task | First useful result |
|---|---|
| Ads generate orders but little profit | Net revenue, pre/post-ad contribution and missing inputs |
| Decide whether to prepare a small product test | Unit contribution, break-even orders and traffic assumptions |
| Prepare a replenishment review | Quantity scenario, inventory gaps and availability dates |
| Should we match a competitor’s price cut? | Promotion duration, comparable variants and contribution per unit |
| Can we scale ads after sending samples? | Sellable stock, orders we can fulfill and stop conditions |

**First run** · [Run a sample](#how-to-use) → [Privacy guide (Chinese)](guides/input-and-privacy.md) → [Prepare evidence](guides/field-pilot.en.md)

**Professional review** · [Decision loop](#continuous-operating-decision-loop) → [BROOK case](#brook-scenario) → [Reproduce the checks](guides/field-pilot.en.md#reproduce-the-checks)
## BROOK scenario
**Synthetic case** · A US pet fountain competitor cuts price from USD 89 to 69. With a matching price, 18% refunds and delivery delayed to day 20, how much creator demand can the seller serve?

| USD except units | Base 0000000 | Seven risks 1111111 |
|---|---:|---:|
| Historical campaign contribution on 500 orders | 8,145 | −5,985 |
| Cash trough | 3,673.18 | −977.70 |
| Next 21 days, shipped / lost units | 407 / 0 | 355 / 215 |
| Forecast contribution at full spend | 4,974.63 | −7,178.35 |

Under stress, base contribution falls to **−754.25 USD**. Half spend and organic plus creator sales pass operating constraints. Pending market access review blocks both. See [the three options and reopening criteria](guides/field-pilot.en.md#brook).
## System Architecture
### Professional capability architecture
Solid arrows show primary handoffs. Dotted arrows show constraints and feedback. Creator samples consume inventory, which can limit ad scaling.

<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/domains.en.svg"><img src="guides/assets/mobile/rule.svg" alt="COPO routes the question · Check rivals, customers, · cash and market access. · Investment and product · CIDM sets spending limits. · PIPM defines the product. · Supply and fulfillment · SPPQ checks capacity and · quality. LIFD checks stock. · Marketing and growth · Reserve samples before ads. · Recheck profit after refunds. · Shared checks · ERDG governs evidence. · ECAE checks causal claims. · LCCA checks local fit."></picture>
```mermaid
flowchart LR
    U["Operating question · event · new evidence"] --> COPO["COPO<br/>Operating posture orchestration"]
    COPO --> CIM["CIM<br/>Competitive facts"]
    COPO --> CIG["CIG<br/>Customer, experience, and growth"]
    COPO --> CIDM["CIDM<br/>Capital and portfolio"]
    COPO --> LTMA["LTMA<br/>Compliance and market access"]
    COPO --> PPFC["PPFC<br/>Pricing, profit, and cash"]

    CIDM --> PIPM["PIPM<br/>Product definition"]
    PIPM --> SPPQ["SPPQ<br/>Supply, procurement,<br/>production and quality"]
    LTMA -.access and continuous compliance.-> SPPQ
    PPFC -.economic and cash boundaries.-> SPPQ
    SPPQ --> LIFD["LIFD<br/>Logistics, inventory, and fulfillment"]

    LIFD --> MBCM["MBCM<br/>Marketing, brand, and campaigns"]
    MBCM --> VLB["VLB<br/>Content creative"]
    MBCM --> CAPM["CAPM<br/>Creator and affiliate"]
    VLB --> PLCO["PLCO<br/>Platform and conversion"]
    VLB --> AAMO["AAMO<br/>Advertising measurement"]
    CAPM --> PLCO
    CAPM --> AAMO
    PLCO --> O["Customer, partner<br/>and operating outcomes"]
    AAMO --> O
    CIG --> O
    CAPM -.samples and demand.-> LIFD
    LIFD -.fulfillable units.-> AAMO
    AAMO -.post-ad contribution.-> PPFC
    CIG -.refunds and repeat sales.-> PPFC
    O --> REVIEW["Review and recompute<br/>capital · economics · competition<br/>quality · compliance"]
    REVIEW -->|new evidence · constraints · cycle| COPO

    ERDG["ERDG governance control plane<br/>objects · evidence · calculations<br/>economics · risk · state<br/>parameters · lineage"] --> Q["Eligibility checks<br/>contracts and redlines<br/>causal claims and localization"]
    ECAE["ECAE<br/>experiments, causality<br/>and incrementality"] --> Q
    LCCA["LCCA<br/>scope, freshness, and transfer ceiling"] --> Q
    Q -.cycle governance.-> COPO
    Q -.claim and localization boundaries.-> O
    REVIEW -.outcome replay and parameter calibration.-> ERDG
    REVIEW -.experiment diagnostics and reproduction.-> ECAE
    REVIEW -.dynamic-fact and transfer calibration.-> LCCA
    classDef control fill:#173954,stroke:#173954,color:#ffffff
    class COPO,ERDG control
```
The fourteen professional capabilities plus ECAE, LCCA, and ERDG are within the current controlled-pilot scope. Each professional capability retains decision sovereignty. ECAE governs causal and incremental claim eligibility; LCCA governs localization scope, dynamic-fact freshness, comparability, and transferability ceilings; COPO orchestrates owner-approved conclusions and dependency order. None may override professional conclusions, approve capital outside its authority, or write externally.
### Continuous operating decision loop
G0 checks evidence. G2 joins product, supply, economics and access checks. G5 traces affected decisions. A blocking condition at any stage takes precedence over the remaining path.

<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/cycle.en.svg"><img src="guides/assets/mobile/rule.svg" alt="G0  Check evidence · List gaps and limit analysis · if evidence is incomplete. · Set limits · Define budget and exit rules, · then product requirements. · G2  Joint review · Check supply, product, costs · and access. Pause affected · actions pending clearance. · Fulfillment and ads · Isolate affected lots. Recheck · stock and ad assumptions. · G5  Replay results · Revisit affected decisions. · Expand, hold, cut or exit."></picture>
```mermaid
sequenceDiagram
    actor U as User/operating event
    participant COPO as COPO
    participant CIM as CIM
    participant CIG as CIG
    participant CIDM as CIDM
    participant PIPM as PIPM
    participant SPPQ as SPPQ
    participant LTMA as LTMA compliance and market access
    participant PPFC as PPFC
    participant LIFD as LIFD
    participant M as Brand · content · creator · page · media
    participant E as ERDG
    U->>COPO: Question, event, or new evidence
    par Facts and constraints
      COPO->>CIM: Competitive facts
      COPO->>CIG: Customer evidence
      COPO->>PPFC: Economic and cash boundaries
      COPO->>LTMA: Compliance and market access
    end
    COPO->>E: G0 evidence qualification
    E-->>COPO: Pass / degrade / block
    break Insufficient evidence to proceed
      COPO-->>U: Report gaps and permitted analysis
    end
    COPO->>CIDM: Capital posture
    CIDM-->>COPO: Budget, stop, and exit boundaries
    COPO->>PIPM: Product definition
    PIPM-->>COPO: Product Definition Packet
    par Product realization
      COPO->>SPPQ: Supplier, sample, capacity, and quality
      COPO->>PPFC: Product economics recomputation
      COPO->>LTMA: Formal product access
    end
    COPO->>E: G2 product-supply-economics-access
    E-->>COPO: Pass / partially accept / block
    break Access pending or redline present
      COPO-->>U: Hold affected actions for owner review
    end
    opt Batch quality incident
      SPPQ->>LIFD: Quarantine batch and recompute availability
      LIFD-->>COPO: Invalidate downstream ad assumptions
    end
    SPPQ->>LIFD: Qualified batch, capacity, and lead time
    LIFD-->>COPO: ATP/CTP, fulfillment, and reverse plan
    COPO->>M: Parallel positioning, content, creator, page, and media work
    Note over COPO,E: For replay, a custodian retains the forecast hash and cutoff
    M-->>CIG: Conversion, acquisition, service, and partner outcomes
    CIG-->>COPO: Outcome Packet
    par Operating review
      COPO->>PPFC: Actual economics
      COPO->>CIM: Competitive change review
      COPO->>SPPQ: Quality and supplier recovery
      COPO->>LTMA: Continuous compliance review
    end
    COPO->>E: G5 lineage closure and selective recomputation
    E-->>COPO: Child cycle and impact closure
    COPO->>CIDM: Actual operating results
    CIDM-->>COPO: Add / hold / reduce / exit
    COPO-->>U: Review status, effective version and next step
```
The sequence shows the cross-phase spine only. The five market capabilities retain separate sovereignty and exchange standard packets. The authoritative capability registry is [`governance/domain-architecture-registry.json`](governance/domain-architecture-registry.json). The whole system uses v2 handoffs and Decision Cycle; the old v1 runtime path is retired.
### Operating data and calculations
<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/data.en.svg"><img src="guides/assets/mobile/rule.svg" alt="Collect records · Orders, payouts, purchases, · stock, ads and cohorts. · Align and verify · Match site, account, SKU, · currency and business day. · Check totals and timing. · Missing or conflicting data · Verify or restrict estimates. · Once verified · Calculate costs and revenue. · Review contribution, cash · trough and lost sales."></picture>
```mermaid
flowchart LR
    A["Gather inputs"] --> K["Align records"] --> D["Check data"]
    D -->|Ready| F["Costs and revenue"] --> G["Margin and risk"] --> J["Review and replay"]
    D -.Gaps or conflicts.-> H["Verify or limit use"]
    classDef control fill:#173954,stroke:#173954,color:#ffffff
    class D control
    %% Reserve the right edge for GitHub diagram controls.
    J ~~~ gutter["#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;"]
    style gutter fill:none,stroke:none
```

<details><summary>Data sources, alignment and calculations</summary>

- Collect orders, settlements, refunds, purchases, FX rates, lots, inbound stock, ads, campaigns and customer cohorts.
- Align account, marketplace, SKU, currency and business day. Check sources, totals and maturity windows. Resolve gaps or conflicts with evidence, or flag estimates and restrict their use.
- Apply FIFO or moving average to lot costs, calculate net revenue and allocate fees. Review pre- and post-ad contribution, cash trough and lost sales.

</details>

[Four-table reconciliation](guides/decision-validation.md) checks arithmetic. Lot, promotion, FX and attribution checks require [source ledgers](guides/stress-audit.md). Connectors define contracts only. Validate each real export version separately.
### Cross-domain constraints and scenarios
<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/scenarios.en.svg"><img src="guides/assets/mobile/rule.svg" alt="Compare ad plans · Full, half or no paid ads. · Deduct samples and holds. · Check six constraints · Cash, stress margin, stock, · break-even volume, quality · and retention. · If a check fails · Log why, revise and rerun. · If checks pass · Compare gains and lost sales. · Hold scaling until cleared. · After clearance · Owner review is required. · No automatic action."></picture>
```mermaid
flowchart LR
    A["Three ad plans"] --> B["Apply stock limits"] --> D["Check constraints"]
    D -->|Pass| E["Compare outcomes"] --> F["Market access"]
    F -->|Confirmed| H["Owner review"]
    D -.Fail.-> R["Revise and rerun"]
    F -.Pending.-> G["Block scaling"]
    classDef control fill:#173954,stroke:#173954,color:#ffffff
    class D control
    %% Reserve the right edge for GitHub diagram controls.
    H ~~~ gutter["#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;"]
    style gutter fill:none,stroke:none
```

<details><summary>Three spending plans, six constraints and approval rules</summary>

- Model full spend, half spend and organic plus creator traffic only. Deduct samples and held stock daily, then recalculate contribution on sellable units.
- Check cash, stress margin, break-even volume, quality, inventory and retention. Record any failure, revise assumptions and rerun.
- Compare contribution and record lost sales for viable options. Unconfirmed market access blocks scaling and requires expert review. Confirmed access still requires owner review. No automatic execution.

</details>

The BROOK regression binds results, gates and revision to each request. Replacing a domain result invalidates the old receipt. Temporary test keys exercise this check without providing independent approvals.
## Professional Capabilities
Choose the primary Skill by the decision that must be made. Platform coverage, professional models, workflows, inputs, outputs, and failure boundaries are linked below. Tap a code or scroll wide tables sideways.

- **Opportunity and product** · [CIDM](category-investment-decision/SKILL.md) · [CIM](competitive-intelligence-monitoring/SKILL.md) · [PIPM](product-innovation-product-management/SKILL.md)
- **Supply and access** · [SPPQ](supplier-procurement-production-quality-decision/SKILL.md) · [LTMA](legal-tax-intellectual-property-market-access-decision/SKILL.md) · [LIFD](logistics-inventory-fulfillment-decision/SKILL.md)
- **Marketing and growth** · [MBCM](marketing-brand-campaign-management/SKILL.md) · [VLB](video-link-breakdown/SKILL.md) · [CAPM](creator-affiliate-partnership-management/SKILL.md) · [PLCO](platform-store-listing-conversion/SKILL.md) · [AAMO](advertising-analysis-measurement-optimization/SKILL.md) · [CIG](consumer-insights-customer-growth/SKILL.md)
- **Finance and coordination** · [PPFC](pricing-profit-finance-cashflow-decision/SKILL.md) · [COPO](cross-domain-operating-posture-orchestration/SKILL.md)

| Skill | Runtime | Decision owned | Entry |
|---|---|---|---|
| **CIDM** | `CIDM-2026.07` + `OSL-v1` | Compare category investment, break-even volume and exit rules. External signals only create candidates. | [Category Investment](category-investment-decision/SKILL.md) |
| **CIM** | `CIM-2026.07` | Distinguish temporary offers from sustained price cuts using dated, comparable products. | [Competitive Intelligence](competitive-intelligence-monitoring/SKILL.md) |
| **PIPM** | `PIPM-2026.07` | Translate needs into specifications, MVPs and roadmaps. Check tolerance stacks and packaging units. | [Product Innovation and Product Management](product-innovation-product-management/SKILL.md) |
| **SPPQ** | `SPPQ-2026.07` | Evaluate suppliers, procurement and capacity. Define batch quarantine, release and recovery conditions. | [Supplier, Procurement, Production, and Quality](supplier-procurement-production-quality-decision/SKILL.md) |
| **LTMA** | `LTMA-2026.07` | Screen legal, tax, IP and market access gaps. Distinguish pending review from clearance. | [Legal, Tax, IP, and Market Access](legal-tax-intellectual-property-market-access-decision/SKILL.md) |
| **LIFD** | `LIFD-2026.07` | Check sellable dates, packs and capacity for replenishment, transfers, fulfillment and lost sales. | [Logistics and Inventory](logistics-inventory-fulfillment-decision/SKILL.md) |
| **MBCM** | `MBCM-2026.07` | Plan positioning and launches. Separate fixed and variable costs for stressed campaign break-even. | [Marketing and Brand](marketing-brand-campaign-management/SKILL.md) |
| **VLB** | `VLB-2026.07` | Analyze creative mechanisms, transfer limits, production spend and affordable acquisition cost. | [Content Creative](video-link-breakdown/SKILL.md) |
| **CAPM** | `CAPM-2026.07` | Assess creator quotes, sample use, demand spikes, rights, affiliate settlement and exit. | [Creator and Affiliate](creator-affiliate-partnership-management/SKILL.md) |
| **PLCO** | `PLCO-2026.07` | Check hero variant availability and diagnose store, image and detail-page conversion. | [Platform and Conversion](platform-store-listing-conversion/SKILL.md) |
| **AAMO** | `AAMO-2026.07` | Reconcile mature contribution and overlapping claims before budgeting, scaling or stopping ads. | [Advertising](advertising-analysis-measurement-optimization/SKILL.md) |
| **CIG** | `CIG-2026.07` | Measure cohort retention in business time and examine repurchase friction and incremental evidence. | [Customer Growth](consumer-insights-customer-growth/SKILL.md) |
| **PPFC** | `PPFC-2026.07` | Recompute pricing, contribution, FX and payout effects to identify cash troughs and funding gaps. | [Pricing, Profit, Finance, and Cash Flow](pricing-profit-finance-cashflow-decision/SKILL.md) |
| **COPO** | `COPO-2026.07` | Validate routes, receipts and dependencies. Escalate conflicts and sequence work within approved limits. | [Cross-domain Operating Posture Orchestration](cross-domain-operating-posture-orchestration/SKILL.md) |
## Global Decision Infrastructure
Shared foundations do not own final business decisions:

| Foundation | Runtime | Question answered | Entry |
|---|---|---|---|
| **ECAE** | `ECAE` · `controlled_pilot` | Is an experiment executable, is the estimand identifiable, what claim grade is allowed, and when must the result be downgraded or redesigned? | [Experiment and Causal Assessment](experiment-causal-assessment/SKILL.md) |
| **LCCA** | `LCCA-2026.07` · `controlled_pilot` | Is a fact applicable to the target market and time, are scopes comparable, how must parameters be converted, and what is the transfer ceiling? | [Localization and Country Calibration](localization-country-calibration/SKILL.md) |
| **ERDG** | `ERDG-CONTRACT-2026.07` | Validate evidence, calculations, decision state and handoffs. | [Governance](governance/erdg/ERDG.md) |

The fourteen professional capabilities share [`ERDG-CONTRACT-2026.07`](governance/erdg/ERDG.md). [ECAE](experiment-causal-assessment/SKILL.md) governs causal-evidence eligibility, while [LCCA](localization-country-calibration/SKILL.md) governs scope, dynamic facts, deterministic conversions, comparability, and transferability ceilings. Domain owners retain their models, thresholds and decisions. COPO coordinates their work.

Before domain reasoning, the [`Prompt Intake Guard`](governance/interaction/interaction-governance.md) routes a request to answer, ask, research, calculate, or block. Only ERDG-passed Decision Packets can compile into operator-facing Playbooks. Dynamic platform claims use [versioned knowledge cards](governance/platform-knowledge/platform-knowledge-contract.md) with evidence status, sources, review dates, and invalidation conditions. External evidence follows the [Connector contract](governance/connectors/connector-governance.md); all current manifests are read-only contracts and grant no external-write authority.

<details><summary>Eight decision governance principles</summary>

1. evidence and counterevidence discipline;
2. auditable economics and statistical estimation;
3. explicit professional ownership;
4. object, evidence, calculation, conclusion, and action lineage;
5. multi-turn selective recomputation;
6. actions with success, stopping, rollback, and exit rules;
7. missing-data, conflict, incident, and pressure handling;
8. long-term calibration by country, platform, category, and lifecycle.

</details>

## How to Use
### 1. Check the environment with a sample
In the repository root, use a Python 3.12 virtual environment. This example uses synthetic data and writes to a fresh temporary directory. See the [setup guide in Chinese](guides/getting-started.md).

```bash
python3 -m pip install -r requirements-dev.txt
python3 -B scripts/run_starter.py ad-profit examples/starter/ad-profit.json --output-dir "$(mktemp -d)/result"
```
### 2. How an agent selects and hands off Skills
“Ads produce orders but little profit. Can we increase spend?” Start with AAMO for mature orders and spend, PPFC for cash and LIFD for sellable inventory. A single question may need only one Skill. COPO coordinates dependencies for complex tasks. Arrows show evidence and constraint flows without implying automatic invocation of every module.
### 3. Review and replay
Check object, cycle, version and permitted use on each handoff. If batch quality changes, recompute inventory before reviewing dependent ad recommendations. Preserve previous judgments and counterexamples. Freeze forecasts before revealing outcomes and require independent review before proposing parameter changes.
## Guidance for Real-World Use
Start with one settled SKU. Preserve export versions, order-to-refund links, cost definitions and independent totals. Keep authorized, de-identified files outside the repository. Withhold future outcomes for replay. [07c model comparison, 08d platform reconciliation and 09b historical replay](guides/field-pilot.en.md) still need real evidence.

Send questions or suggestions to `chensaye1@gmail.com` or `chensaye1@outlook.com`. Keep credentials, customer identities and raw financial reports private.
## System Value and Long-Term Defensibility
For the same price cut, finance asks about contribution per order, warehouse teams ask when stock runs out, and marketing asks whether demand can be served. Align marketplace, SKU, currency and observation window before resolving differences in data, assumptions or authority.
### Why stronger general-purpose models do not replace it
A model upgrade should preserve the evidence available at decision time, calculation version, owner, alternatives and stopping rules. Compare markets, price bands and lifecycle stages separately before transferring a finding.
### The compounding mechanism of long-term use
Authorized, deduplicated and independently reviewed mature outcomes can inform operating benchmarks. Include failures, unexecuted plans and exits when examining forecast errors and concurrent changes. Add counterexamples to regression tests and review parameter changes separately.

<details><summary>Audience, versions and domain responsibilities</summary>

Current release train: `2026.07`; target architecture: `CBDS-ARCH-2026.07`; shared contract: `ERDG-CONTRACT-2026.07`.

CrossBorder Decision Lab is built for cross-border operators, brands, investors, and professional teams. It connects category investment, competitive intelligence, product, supply/procurement/production/quality, legal/tax/IP/market access, pricing and finance, fulfillment, conversion, advertising, partnerships, content, marketing, and customer growth into fourteen professional domains that can operate independently and collaborate under shared decision contracts.

The system combines fourteen professional decision capabilities with three global foundations. COPO orchestrates cross-domain work; CIDM, CIM, PIPM, SPPQ, LTMA, PPFC, LIFD, MBCM, VLB, CAPM, PLCO, AAMO, and CIG retain their respective professional sovereignty. ECAE, LCCA, and ERDG govern causal eligibility, localization applicability, and shared decision contracts. Core engineering and L1–L3 release gates are complete, with maturity at `controlled_pilot`. L4 will advance through real use, outcome replay, parameter calibration, and independent assurance; until then, production automation, high-stakes use, and external writes remain unavailable.

</details>

## Current Capabilities
The current version provides fourteen professional decision Skills that have completed their expert-level L1–L3 repository gates and can operate independently or collaborate across domains. It includes:

| Evidence dimension | Current state | What it demonstrates | What it does not demonstrate |
|---|---:|---|---|
| Professional capabilities | 14 domains | sovereignty, independent operation, and cross-domain contracts | real operating effectiveness |
| Global foundations | ERDG, ECAE, LCCA | governance, causal eligibility, and localization applicability | final business authority |
| Normalized evaluations | 835 source cases | scenario, failure, and semantic coverage | 835 real operating cases |
| Professional validation | 34 entrypoints | executable semantic, report-contract, and numerical recomputation | production maturity |
| Anti-tamper validation | 12 mutation classes | critical guards cannot be silently removed or weakened | external independent assurance |
| Current maturity | `controlled_pilot` | L1–L3 engineering gates complete; controlled pilots allowed | production automation, high-stakes use, or external writes |

[10a–10o](guides/stress-audit.md) covers 9 products, 28 checks and 50 combined perturbations. [11a–11r](guides/joint-operations-audit.md) covers 128 scenarios, 384 options and two rounds. Frequencies measure test coverage, not risk probabilities.

The unified professional engineering release contract is documented in [`governance/professional-engineering-release.md`](governance/professional-engineering-release.md). The shared report contract is registered in [`governance/report-contract-registry.json`](governance/report-contract-registry.json) and validated by `scripts/validate_report_contracts.py`. ECAE and LCCA have completed their L1–L3 controlled-pilot gates and 13/13 consumer-contract acceptances; local fixtures and read-only preflight cases make no production-evidence claim. Run the repository-wide release validator to recompute the current state. L4 production dual-runs, real-outcome calibration, external qualification, and independent non-implementer review remain separate.

The system is not tied to a single foundation-model provider. Models can continue to improve while professional decision contracts, calculation tools, operating benchmarks, and historical assets remain continuous.

<details><summary>Engineering coverage and report checks</summary>

- professional scenario and lifecycle coverage;
- deterministic economics and statistical estimation tools;
- single-Skill, cross-Skill, and multi-turn execution;
- extreme combinations, conflicts, missing inputs, failures, and pressure tests;
- evidence, calculation, conclusion, action, and version lineage;
- professional ownership, risk redlines, stopping, rollback, and exit governance;
- repository-wide automated validation and release gates.

</details>

## Quality and Safety
- Current platform rules, regulations, prices, and market facts are checked at execution time.
- Platform attribution, correlation, prediction, and causal incrementality remain distinct.
- Until L4 closes, real production decisions, high-stakes use, automated execution, and external writes must fail closed; synthetic or read-only preflight evidence cannot be relabeled as production evidence.
- Financial conclusions separate facts, user inputs, benchmarks, and scenarios.
- Legal, tax, intellectual-property, and regulatory matters retain qualified ownership.
- The system does not support deceptive claims, fake engagement, infringement, review manipulation, or platform evasion.
- Content transfer focuses on reusable mechanisms and test logic rather than copying protected expression.
## Featured Capability Update: OSL-v1
CIDM includes the governed `OSL-v1` opportunity-signal layer. It clean-room reimplements external research ideas as eight deterministic candidate-signal families with multi-source field quality, five composition playbooks, effective-supply/VOC analysis, proof-bound CIDM-to-PLCO handoff, partial-failure DAG execution, R0–R4 recovery, an independent oracle, and 13 source mutations. The layer expands candidate coverage only; it cannot directly change the seven-dimension score, capital posture, or cross-domain sovereignty. The authorized 20-case blind replay, 20-person non-implementer comprehension test, and forward calibration remain open, so this is not a production-maturity claim.

<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/signals.en.svg"><img src="guides/assets/mobile/rule.svg" alt="Trace evidence · Record source and timing. · Test other explanations. · Build candidates · Cross-check 8 model types. · Group 12 signal types into · 5 playbooks. · CIDM review · Apply 5 gates and 7 criteria. · A veto overrides the score. · Decision and replay · Enter, test, watch or pass. · Freeze affected actions if · evidence expires. Reassess."></picture>
```mermaid
flowchart LR
    RAW["External research evidence"] --> ADP["Evidence Adapter<br/>normalization · freshness · source · lineage"]
    ADP --> CON["Signal contract<br/>object · window · counterevidence · alternatives"]
    CON --> MOD["8 deterministic models"]
    MOD <--> ORA["Independent Oracle<br/>state and metric dual calculation"]
    ORA --> SIG["12 canonical signals"]
    SIG --> PLAY["5 composition playbooks<br/>Required · Supporting · Counter · Veto"]
    PLAY --> GATE["CIDM five gates<br/>seven-dimension score"]
    GATE --> CARD["Rapid Decision Card<br/>Enter · Test · Observe · Reject"]
    CARD --> HAND["Governed handoff<br/>PPFC · SPPQ · LIFD · PLCO"]
    HAND --> OUTCOME["Operating outcomes and new evidence"]
    OUTCOME --> REVIEW["Outcome replay<br/>counterexamples · drift · calibration"]
    REVIEW -->|next decision cycle| ADP
    GATE -->|redline / veto| BLOCK["Blocked<br/>cannot be offset by a high score"]
    CARD -.evidence invalidated.-> DRIFT["Evidence invalidation<br/>field drift · definition change"]
    DRIFT --> FREEZE["Freeze affected actions"]
    FREEZE --> RECOMPUTE["Impact closure · domain recomputation<br/>new effective decision"]
    RECOMPUTE -.next decision cycle.-> ADP
    EXT["External gates remain closed<br/>blind replay · non-implementer test · forward calibration"] -.limits maturity.-> CARD
```
The diagram shows how candidate discovery is governed, not a parallel investment-scoring system. Redlines, vetoes, and evidence invalidation take precedence and trigger blocking or recovery; the signal layer cannot approve investment, inventory, page, or advertising actions.
## Repository Navigation
<details><summary>Browse directories, contracts and release tools</summary>

| Location | Purpose |
|---|---|
| [Field guide](guides/field-pilot.en.md) and [starter examples](examples/starter/) | Reconciliation, replay, sample inputs and checks |
| Fourteen professional capability directories | Professional workflows, models, references, and tests |
| [`evaluations/`](evaluations/) | Single-Skill, cross-Skill, multi-turn, adversarial, and extreme scenarios |
| [`governance/`](governance/) | Ownership, maturity, change-impact, and shared contracts |
| [`governance/erdg/`](governance/erdg/ERDG.md) | ERDG economics, risk, evidence, state, parameters, lineage, and cross-domain governance |
| [`experiment-causal-assessment/`](experiment-causal-assessment/SKILL.md) | ECAE experiment design, causal qualification, evidence grades, diagnostics, reproducibility, consumer acceptance, and reserved L4 gates |
| [`localization-country-calibration/`](localization-country-calibration/SKILL.md) | LCCA localization scope, dynamic facts, deterministic conversion, comparability, transferability, consumer acceptance, and reserved L4 gates |
| [`governance/foundation-capability-registry.json`](governance/foundation-capability-registry.json) | ECAE/LCCA identities, capabilities, consumers, sovereignty, and maturity |
| [`governance/report-contract-registry.json`](governance/report-contract-registry.json) | Report, decision card and structured output contracts |
| [`governance/interaction/`](governance/interaction/interaction-governance.md) | Prompt Intake Guard and controlled Decision Packet-to-Operator Playbook compilation |
| [`governance/platform-knowledge/`](governance/platform-knowledge/platform-knowledge-contract.md) | Versioned, expiring platform knowledge cards for PLCO, AAMO, and LIFD |
| [`governance/connectors/`](governance/connectors/connector-governance.md) | Read-only SP-API, Seller Central, ads, and ERP evidence contracts plus Action Gateway |
| [`scripts/`](scripts/) | Repository validation, scoring, integration, and release gates |
| [`.github/workflows/expert-release.yml`](.github/workflows/expert-release.yml) | Automated release-quality gate |
| [`requirements-dev.txt`](requirements-dev.txt) | Locked dependencies for local and automated validation |
| [`RULES.md`](RULES.md) | Maintenance, versioning, testing, and release rules |
| [`README.md`](README.md) | Chinese project homepage |

</details>

## Copyright
Copyright © 2026 Miles Chen. All rights reserved.

CrossBorder Decision Lab and its original decision frameworks, scoring models, workflows, documentation, and code are protected by copyright. They may not be copied, modified, distributed, sublicensed, sold, commercially used, or used to create derivative works without prior written permission from the copyright owner. See [LICENSE](LICENSE).
