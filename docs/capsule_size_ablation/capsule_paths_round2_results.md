# Capsule coverage round two

B is the frozen incumbent. D greedily diversifies four offline capsule-ID postings. H also adds bounded missing KB facts to immutable host views: boundary allowance 270→334 and at most one extra radius edge. H changes construction; all methods preserve the base ordered seed pool, cap-24 predicted plans, lexbeam reader, 32k ceiling and online limits. No gold labels enter routing.

| DEV | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | Total p50/p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| B | 0.92679 | 0.93160 | 0.83895 | 0.89911 | 0.70667 | 19.04/31.12 |
| D | 0.92679 | 0.93863 | 0.85533 | 0.90692 | 0.74333 | 18.72/31.44 |
| H | 0.92679 | 0.94871 | 0.92258 | 0.93269 | 0.81667 | 18.68/30.86 |

Frozen selection: **H**. Three rotating measured passes, 2,700 complete rows, 900 deterministic method/question pairs. B reproduces archived DEV evidence, predictions and scores exactly. Acceptance requires +.0100 three-hop F1, preserved overall F1/EM and short hops, exact null/one-step parity, zero violations, p50≤1.20B and p95≤min(1.25B,50 ms).

D: PASS; failed checks: .
H: PASS; failed checks: .

Lock SHA-256 `f0d70d4c576db8932a1577f72b676123376befdcb38c3aba9fc0181f2a4934ab`. Incumbent B's historical TEST3-hop F1 .799338 remains the prior reference.
Inference parity: {"passed": true, "n": 300, "mismatches": [], "nulls": 15}

Fresh-process B preparation: 25.06 s; peak working set 1627.1 MiB; auxiliary working-set delta 486.3 MiB.
Fresh-process D preparation: 31.63 s; peak working set 1632.8 MiB; auxiliary working-set delta 491.1 MiB.
Fresh-process H preparation: 70.34 s; peak working set 2197.1 MiB; auxiliary working-set delta 1055.3 MiB.

Independent H build audit: {"passed": true, "missing_before": 3963, "missing_after": 0, "added_memberships": 7820, "changed_hosts": 1455, "manifest_version": "9fa61f9cf8ffeb670ff5f78e8ceb0493b9cc914cd14335f291c3dacc6496ee90"}

| Historical TEST regression | Hop | F1 | EM | Total p50/p95 ms |
|---|---:|---:|---:|---:|
| B | 0 | 0.85514 | 0.66000 | 16.05/30.91 |
| B | 1 | 0.82553 | 0.73000 | 22.25/36.34 |
| B | 2 | 0.94055 | 0.81000 | 11.74/39.36 |
| B | 3 | 0.79934 | 0.44000 | 14.32/26.21 |
| H | 0 | 0.89408 | 0.77333 | 15.64/29.85 |
| H | 1 | 0.82553 | 0.73000 | 22.39/33.15 |
| H | 2 | 0.97850 | 0.91000 | 11.61/29.77 |
| H | 3 | 0.87821 | 0.68000 | 14.30/25.14 |

Legacy B predictions/proofs/scores match v2. No selection follows regression; intervals are saved separately.

Fresh three-hop TEST500 confirmation: **disjoint from documented history only**. Identities exclude documented histories and all vanilla train/dev question texts. All evidence/reader outputs were hashed before official answer joins. No cases were replaced. The cohort is independent of regression outcome and is never pooled with TEST300.

Primary confirmation: {"n": 500, "primary": "H", "bootstrap_replicates": 10000, "seed": 6122618, "stratified_within_hops": false, "f1": 0.8682601173774335, "f1_ci95": [0.8414376392680294, 0.894022243308499], "f1_delta": 0.0827555414651022, "f1_delta_ci95": [0.06463217520531327, 0.10252966618256838], "em": 0.682, "em_ci95": [0.642, 0.724], "em_delta": 0.194, "em_delta_ci95": [0.16, 0.23], "recall": 0.8626361023110339, "recall_ci95": [0.8357916433004624, 0.8884549698999198], "recall_delta": 0.08984001830357564, "recall_delta_ci95": [0.07190838999754784, 0.10866020543604119], "point_target_pass": true, "lower_bound_target_pass": true}

Final independent verification: {"passed": true, "extension": {"passed": true, "missing_before": 3963, "missing_after": 0, "added_memberships": 7820, "changed_hosts": 1455, "manifest_version": "9fa61f9cf8ffeb670ff5f78e8ceb0493b9cc914cd14335f291c3dacc6496ee90"}, "dev_rows": 2700, "repeat_pairs": 900, "verified_proof_rows": 2500, "verified_edge_capsule_pairs": 1924707, "added_edge_proofs": 604, "max_context_tokens": 31999, "max_opened_memberships": 88269, "fallback_base_evidence_verified": true, "violations": 0}

All online lookup, expansion, packing, attempted routes and fallback are timed. Preparation, scoring and proof unions are outside timing; planner inference and final answer generation are excluded. Microsoft rows in the parent report remain the three fixed indexed BFS extensions of GraphRAG 3.3.0 LocalSearchMixedContext; no native hop switch exists. Papers, ZIPs and first-cycle reports are preserved.

Supplementary validation and confirmation accounting: all 26 frozen path tests, 20 round-two tests and 8 Microsoft parity tests pass. The Microsoft venv used its own Python/dependencies with the existing pytest installation appended to its module search path. Independent cohort verification checked all 368,420 vanilla train/dev question rows, 39,757 historical excluded IDs and 376,081 excluded normalized texts from 6,890 recorded sources; no scan errors were recorded. 12,982 identities were eligible before the fixed 500 digest ordering. Unavailable or unlogged histories remain a limitation. Repeated entities/templates may make an IID question bootstrap optimistic.

| Fixed three-hop confirmation (500 each) | F1 | EM | Recall | Total p50/p95 ms | Guard trips |
|---|---:|---:|---:|---:|---:|
| B | 0.785505 | 0.488 | 0.772796 | 17.71/33.65 | 1 |
| H | 0.868260 | 0.682 | 0.862636 | 17.42/29.96 | 1 |

All 50 null plans and every fallback remain in each 500-question denominator. Each method had one enforced guard trip: {"B": {"frontier": 1}, "H": {"frontier": 1}}; both used the unchanged base fallback, with attempted work charged and no budget/provenance violation or reader overflow. H's F1 point estimate and its 95% interval lower endpoint both exceed .75. No selection followed either TEST result.
Combined preparation peak was 2659.0 MiB. Real wall time for 500 question-only planner predictions was 39.04 s, separately excluded from retrieval/reader timings. Added H memberships are 7,820/2,909,763 (0.2688%); all 3,963 initially missing facts are represented after construction. These payloads use the disclosed 334-boundary relaxation.
Historical regression overall paired F1 gain is 0.038938, 95% stratified CI [0.024037663015257494, 0.056291941644699334]; three-hop gain is 0.078868, CI [0.0441106631286849, 0.12135543698854684]. H's historical three-hop F1 .878206 exceeds .75 and B's preserved .799338 reference; one-hop F1 is unchanged and two-hop F1 improves.

The earlier rejected pre-lock schema-peek command never executed. No test access from that rejected command is claimed. No algorithm, threshold, cohort, seed or parameter was changed after freeze.
