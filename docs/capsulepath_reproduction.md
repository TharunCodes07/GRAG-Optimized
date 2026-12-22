# CapsulePath final paper and reproduction

The final manuscript is `final paper/CapsulePath_IEEE.pdf`. Upload
`final paper/CapsulePath_IEEE_Source.zip` to Overleaf and compile `main.tex` with
pdfLaTeX. The extracted source includes editable TikZ, generated tables, a result
ledger, source hashes, and the original publication checks. The earlier paper in
`docs/capsule_size_ablation/ieee_paper.tex` describes an earlier experiment.

## Source map

| Paper component | Source |
|---|---|
| Bounded path packing and frontier acquisition (C/P/B) | `src/optimized_grag/retrieval/capsule_paths.py` |
| Diverse postings and offline coverage repair (D/H) | `src/optimized_grag/retrieval/capsule_paths_round2.py` |
| Base capsules and initial routing | `src/optimized_grag/partitioning/`, `src/optimized_grag/retrieval/capsule_index.py`, `scripts/capsule_generation_ablation.py`, `scripts/capsule_size_study.py`, `scripts/capsule_deep_campaign.py` |
| Shared lexbeam reader | `scripts/capsule_3hop_campaign.py` |
| LAYA inference, training, candidate generation | `scripts/laya_followup.py`, `scripts/laya_path_pilot.py`, `scripts/capsule_pool_width_experiment.py` |
| Microsoft GraphRAG index and baseline | `scripts/prepare_microsoft_graph.py`, `scripts/benchmark_microsoft_graphrag.py`, `scripts/score_microsoft_comparison.py` |
| Matched indexed 1/2/3-hop extensions | `scripts/benchmark_hop_depth.py`, `scripts/validate_hop_depth.py`, `tests/test_hop_depth_study.py` |
| First-round dev selection and regression | `scripts/benchmark_capsule_paths.py`, `scripts/verify_capsule_path_results.py`, `tests/test_capsule_paths.py` |
| Second-round selection, confirmation, and proof audit | `scripts/benchmark_capsule_paths_round2.py`, `scripts/verify_capsule_paths_round2.py`, `scripts/verify_round2_review.py`, `tests/test_capsule_paths_round2.py` |
| Comparison reports | `scripts/report_hop_depth.py`, `scripts/report_capsule_round2.py` |
| Original dev diagnostics and artifact finalization | `scripts/capsulepath_research/` |
| Paper tables and ledger | `final paper/latex source/evidence/build_tables.py` |
| Portable evidence packaging and verification | `scripts/capsulepath_release.py` |

The source files named in the frozen selection locks retain their exact bytes.
The research helper copies were originally kept inside ignored experiment
caches. Their historical locations and source snapshots also remain in the
evidence archive. They are archival scripts, including a one-time finalizer
that mutates run metadata; use the release verifier for routine validation.

## Frozen evidence included in Git

`artifacts/paper/capsulepath_evidence.zip` contains the original first- and
second-round results, per-query evidence/provenance proofs, cohort identities
and exclusions, cached plans, token costs, construction manifest, source
snapshots, dev diagnostics, Microsoft matched runs, parity records, selection
locks, and saved audits. `artifacts/paper/capsulepath_evidence.json` lists every
archived hash and the omitted model-weight hash. Files inside the ZIP are
relative to `artifacts/cache/`.

```powershell
python scripts/capsulepath_release.py verify
python scripts/capsulepath_release.py verify --tables
```

The first command uses only the Python standard library. It checks the archive,
the historical run's 67 hash records (66 archived files and one external model
weight recorded by hash), both source locks, the manuscript ledger, PDF, Overleaf
ZIP, and research helper copies. It verifies the recorded external weight hash
against the original manifest; it does not claim to verify unavailable weights.
The second command also needs NumPy. It regenerates all five tables in a
temporary directory with the original authoring script, then compares their
bytes using the delivered tables' newline convention. It leaves the paper and
local caches intact.

To inspect the original artifacts in a fresh checkout, extract into an empty
cache directory; avoid overwriting an active run:

```powershell
python -m zipfile -e artifacts/paper/capsulepath_evidence.zip artifacts/cache
```

## Rerunning experiments

The full historical runs additionally require the MetaQA native KB/vanilla QA
files, the original capsule-build pickle, the Microsoft GraphRAG index, and the
LAYA model/checkpoint and external LAYA package. These generated artifacts,
datasets, and model weights are not bundled in Git. Their fingerprints and
historical locations are preserved in the locks, `planner_pin.json`, and index
input manifest. The implementation and construction/training scripts are in the
source map above. Frozen plans are bundled, so table reproduction requires no
model inference.

The historical runners deliberately retain their original Windows paths,
output-directory guards, and immutable input/source fingerprint checks.
`benchmark_capsule_paths*.py` accept `--data`; the round-two planner and history
roots and some older scripts have recorded machine-specific paths. Recreating
those paths/assets is required for an exact replay. Porting them or retraining
with different weights constitutes a new run with new fingerprints; do not
rewrite the archived locks to accept changed inputs. The evidence archive alone
is sufficient for release verification and exact table regeneration, not for a
fresh timed benchmark. File extraction times do not establish original scoring
chronology; original chronology/audit records are retained as historical evidence.

The measured Microsoft environment used GraphRAG, graphrag-common and
graphrag-vectors 3.3.0, tiktoken 0.14.0, pandas 3.1.2, NumPy 2.5.5,
LanceDB 0.38.0, and PyArrow 25.0.1. Keep it isolated from the CUDA LAYA
environment. Project dependencies are in `requirements.txt`; the original
LAYA setup is in `scripts/setup_laya_followup.ps1`. Exact planner dependency
versions and source hashes are preserved in the round-two selection lock and
planner pin.

Focused checks, in environments containing their dependencies:

```powershell
python -m pytest tests/test_capsule_paths.py tests/test_capsule_paths_round2.py -q
# Run with the isolated GraphRAG environment and pytest available:
python -m pytest tests/test_hop_depth_study.py -q
```

The original measured study passed 46 capsule tests and eight Microsoft parity
tests. The [protocol](capsule_size_ablation/hop_depth_protocol.md),
[first-round report](capsule_size_ablation/capsule_paths_results.md),
[second-round report](capsule_size_ablation/capsule_paths_round2_results.md), and
[final comparison](capsule_size_ablation/hop_depth_round2_comparison.md) describe
the selection rules and results. C/P/B and B/D/H are nested development
ablations. The historical 300-question regression panel is separate from the
500-question cohort, which is disjoint from documented history only. Microsoft
rows are indexed BFS extensions with a shared symbolic reader. Reported timing
excludes planner inference, loading, offline construction, and answer generation.
