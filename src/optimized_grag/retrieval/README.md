# Capsule retrieval

The frozen planner-free framework is documented in `docs/framework_method.md` and `docs/framework_final_report.md` at the repository root. Its shared profile lives in `src/optimized_grag/profiles.py`; legacy dataset presets are separate.

A query is embedded and linked to graph entities. Exact native seeds use an inverted capsule index; other queries use semantic candidates and additive reranking. The primary profile selects eight capsules. Native path search merges bounded capsule neighborhoods plus one-hop seed expansion, searches up to three edges, and renders at most 12 paths. The same limits apply to every hop group. Direct full-graph search and the learned planner are off in the primary study.

Document queries combine capsule sources with dense chunk candidates and use the shared hybrid evidence ranker. Co-occurrence walks are not treated as semantic facts, so document path enumeration is off. Original source snippets render first, followed by graph facts; capsule previews are routing metadata, not factual evidence. Returned evidence units describe exactly what was rendered.

The semantics switch controls capsule and relation-label similarity. Dense document retrieval remains active in the semantics-off ablation. R-GCN is optional, fingerprint-bound structural reranking; it is off in the primary profile. See the final report for measured effects rather than inferring usefulness from component availability.
