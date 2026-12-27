<!-- coderabbit-ai-generated:v1 -->

# MAX benchmark parity | WP001 R1

**Status: internal pilot.** Equal rigor means applying the same rules for scope, evidence, limits and independent review to both MAX infrastructure and the products it qualifies. It does not require identical numeric limits for different workloads. The register is a proposal; no thresholds are activated and no release or external conformity decision is issued.

## Register, applicability and evidence

[Canonical R1 register](../../config/benchmark-parity.json) records both scopes, the criterion, evidence, accountable function and remediation for every benchmark. The approved profile's applicability decisions must be explicit per version and target. Missing applicability, approved threshold, or evidence remains unverified; non-applicability requires a scoped reason and independent review if required by policy. A skipped or missing check cannot count toward a pass. The reference guidance below does not supply MAX thresholds.

| Benchmark | Standards or framework mapping | Applicability and required evidence |
| --- | --- | --- |
| BP-01 infrastructure reproducibility | Factory [five-tier procedures](../five-tier-production-001-qualification.md); [NIST SSDF v1.1](https://csrc.nist.gov/pubs/sp/800/218/final) is related release integrity guidance. | Exact pins, controlled jobs, manifests and hashes for both sides. Reproduction of bytes is narrower than full secure-development practices. |
| BP-02 architecture | ISO/IEC/IEEE 42010:2022 candidate, architecture description. | Versioned viewpoints and interfaces, model decisions, dependencies and compatibility vectors; compare to formally adopted requirements separately. |
| BP-03 quality | [ISO/IEC 25010:2023](https://www.iso.org/standard/78176.html) candidate product quality model; [WCAG 2.2](https://www.w3.org/TR/WCAG22/) reference for applicable Web interfaces. | Apply target-specific U06 gates. Compare an infrastructure operator UI and a product UI at the same applicable accessibility conformance level, with automated and manual observations. Headless targets need a reviewed applicability decision. |
| BP-04 security and integrity | [NIST SSDF v1.1](https://csrc.nist.gov/pubs/sp/800/218/final) practice guidance; [ISO/IEC 27001:2022](https://www.iso.org/standard/27001) candidate for the organization's information security management scope. | Build/worker boundaries and product access controls require distinct evidence, review and scope. A synthetic authorization denial is useful evidence for one vector; it does not qualify an operational control or a management system. |
| BP-05 and BP-06 performance and recovery | Product quality model candidate and [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/), a practice framework. | Workload, target, sample method and separate limits must be approved. Check recovery windows and state loss separately from uptime and latency. |
| BP-07 and BP-08 complexity and utilization | Product quality model candidate for maintainability and performance efficiency; MAX internal measurement proposals. | Use matched language, graph scope, runtime measurement boundaries and controlled workload; compare like units and report observation windows. |
| BP-09 operations and governance | [Factory qualification lifecycle](qualification-lifecycle.md), [release evidence integrity](release-evidence-integrity.md) and SRE SLO guidance. | Exact environment and release runbook evidence, reviewer decision, incident/rollback traces and retained findings. |

NIST, W3C and Google public reference pages were reachable during this review. ISO catalogue access returned HTTP 403 in this environment; ISO/IEC and ISO/IEC/IEEE mappings are candidates. MAX-STANDARDS must pin authoritative copies, confirm edition, applicable clauses, effective dates and review conditions before any normative use. No certification or formal conformity assessment was performed.

## Infrastructure and product/platform assessment

| Target | Evidence and reuse | Parity disposition |
| --- | --- | --- |
| Factory local Python ↔ all five scaffold products | BP-01 reuses existing qualification and matches verified manifests from two jobs per tier. Negative controls show denial and one repair. Both BP-01 sides use correlated shared traces. | Fixture observation only. Shared traces are not independent assessment of the infrastructure. |
| BEEMAX, MAX-GOVERNOR and approved worker dispatch ↔ protected product operations | Prior local synthetic authorization, replay, provenance and ICV tests; operational assignment, issuer, custody and environment still need evidence. | BP-02/04/09 unverified for operational scope. |
| MAX-CORE and MAX-SIM ↔ simulations and connected platforms | Pinned source inspection found MAX-CORE test/build commands, deterministic model code and Portal evidence types. Prior local SIM fixture evidence is historical and profile specific. | Environment/load, product model, independent validation and versions are unresolved. |
| Web/PWA operators ↔ product UI | Reuse U06 gates and conditional local browser/recovery evidence. WCAG mapping calls for appropriate manual verification plus automation on both interfaces. | No current paired browser or accessibility qualification. |
| Android/iOS/desktop tooling ↔ installed products | Reuse existing packaging recipes, worker readiness and per-destination qualification. | Actual builds/installation, accessibility, hardware budgets and independent review remain target specific and unverified here. |
| MAX-RENDER and MAX-TECH platform services ↔ graphical/enterprise products | Reuse registered profiles, headless render seam and package verification where compatible. | No approved production profile or paired rendering/device evidence in this assessment. |
| MAX-INSTITUTE methods | Portal research and command-plane records specify method, reproducibility, provenance and review; sports benchmarks are domain specific. | Reuse accountable method and custody concepts. No adopted cross-MAX measurement policy or independent evaluator appointment identified. |

Reviewed Portal main at `1a664f55548495005c63da8e57cf8c7f0007fdce`: `docs/MAX_INSTITUTE_OVERVIEW.md`, `docs/architecture/max-institute-command-plane.md`, `docs/architecture/audits/MAX-TECHNICAL-DEBT-AND-GAPS.md`, `max-core/package.json`, `apps/worker/src/bemax/evidence/qualification.ts` and `services/sports-accuracy/nfl-closing-benchmark.ts`. The sports benchmark and BEEMAX evidence contracts do not cover enterprise parity. The Factory's existing U06, acceptance and five-tier code remains in place. Q5+ baseline work verified the Factory and the Orbital Survey headless scaffold, with the authenticated playable product, approved NEW-LOOK Q5+ delta and controlling MAX-TECH thresholds unresolved.

## Measurement rules

| Dimension | Method and units | Interpretation |
| --- | --- | --- |
| Complexity | Compare pinned baseline and candidate with one analyzer and graph rule set for each language. Record per-function decision counts (including the analyzer's treatment of Boolean branches), p95, maximum, changed-function count, module fan-out and dependency cycles. Keep generated/test code in explicitly separate populations. | Preserve the distributions; a repo-wide average or lines-of-code count cannot establish maintainability. Evaluate hard boundary rules separately from an approved complexity budget. |
| Utilization | CPU utilization = CPU seconds / (assigned cores × elapsed seconds); worker-slot utilization = busy slot seconds / available slot seconds; peak memory = measured peak bytes and percent of enforced limit. Measure GPU busy time only on a defined device where supported. | Retain the capacity source, contention/queue state, time window, resource limits and load. Compare utilization alongside p95 latency, throughput and failures; deliberately excluded or missing samples need an explanation. Zero or unknown capacity yields an undefined ratio. |
| Performance and stability | Pin machine/device, runtime, data, sample size, concurrency, warm/cold policy and percentile method. Report latency in milliseconds, attempts and successes, throughput per interval, recovery time and recoverable state loss. Use predeclared success and recovery events. | R1 process times are per local product case, not calibrated tail latency or a load budget. No utilization, complexity, representative performance or RTO/RPO verdict is derived from them. |
| Evidence and independence | Record benchmark/profile revisions, both artifact and configuration inputs, exact command/tool/version, environment/workload, actual samples, UTC scope, immutable references and hashes, owner, separate evaluator and reviewed exclusions. | Digests check identity after a trusted pin. An independent assessor must verify custody, sample coverage and repeat the result when appropriate. Any formal conformity claim requires an appropriately authorized independent assessment and separate scope; an internal evaluator cannot confer it. |

## Remediation register

Roles indicate accountability to be confirmed; they do not imply appointment.

| WP | Benchmarks | Accountable function | Exit evidence and dependency |
| --- | --- | --- | --- |
| WP-BP-01 | BP-02 | MAX-CORE architecture and MAX-STANDARDS | Approved Q5+/MAX-TECH target/profile, full versioned interface inventory, mapped clauses and enforced compatibility vectors. |
| WP-BP-02 | BP-01/03 | Factory, product owners and MAX-QA | Reuse the pilot and U06; approve both target scopes, close the pre-existing documentation gate failures and obtain independently reviewed blocking test results for both. |
| WP-BP-03 | BP-04 | MAX-GOVERNOR and security stewardship | Obtain authorized test environment, pinned provenance and reviewed evidence of denial, revocation and integrity controls on both sides. Requires scoped authority and custodian. |
| WP-BP-04 | BP-05/06 | MAX-TECH and service/product operators | Approve SLOs, RTO/RPO, workloads and sample windows; retain paired load, fault and restore evidence. Requires representative runtime and a scoped rehearsal. |
| WP-BP-05 | BP-07/08 | MAX-INSTITUTE methods steward, MAX-CORE and platform owners | Pin graph/analyzer, inventory and resource instrumentation; collect baseline/candidate series with budgets and an independent methodology review. |
| WP-BP-06 | BP-09 | MAX-QA, evidence custodian and operations | Secure reviewer assignment, rated applicability, immutable retained evidence and an attributable runbook/rollback result. Preserve prior decisions and record lineage. |

## Q5+ and MAX-TECH intake contract

Attach the report as a supplemental qualification record for the exact Q5+ release candidate and MAX-TECH environment. Pin the register and report digests in custody and record the existing U06 job, profile and artifact IDs for each applicable product/platform and the corresponding infrastructure environment. Record approved thresholds and applicability separately from this candidate register. Require both sides to pass each applicable benchmark under approved methods with independently reviewed evidence where required. Failure or unverified evidence remains open in the remediation register. Reassess affected scopes on source, environment, profile, evidence or ownership changes. Existing acceptance records, Gate A/Gate B, and AUTH-0 through AUTH-4 remain separate. There is no automatic promotion, Gate hook or production activation.

Run from the Factory root, with Python 3.11 or later, no installed dependencies:

```sh
run_dir="$(mktemp -d)"
PYTHONPATH=src python3 -m tools.benchmark_parity "$run_dir/evidence"
PYTHONPATH=src:tests python3 -m unittest -v test_benchmark_parity
```

Use a new evidence path. Review `benchmark-parity.json`, the referenced qualification JSON, and the two manifest references under the fixture evidence root. The report hashes the exact registry bytes used. Compare the curated artifact inventories, pair counts and dispositions across runs; identifiers, timings and job-specific audit hashes are expected to differ.
