# Combined planner dataset: practical V1

Ready files: `v1_train.jsonl`, `v1_validation.jsonl`, `v1_provenance.jsonl`, `v1_manifest.json` in `C:\Users\tharu\.t3\worktrees\Final - yr - multi sub\t3-f6701af0-9c58bf0152eb5c6f\artifacts\cache\combined_graph_planner_v1`.

21,178 decisions from 21,178 normalized natural source questions. Counts by split/source: `{"train":{"2wiki":13828,"metaqa":4309,"multihop_rag":956},"validation":{"2wiki":1329,"metaqa":637,"multihop_rag":119}}`.

Each record gives a natural TRAIN question, full quoted evidence/KB facts and shuffled choices of passage bundles. Select a complete-support bundle or none if none of the supplied bundles suffices. Multiple valid alternatives share the gold probability. Model inputs contain no gold answers/type/hop/support labels; provenance is separate.

MetaQA uses official TRAIN vanilla/NTM questions for all three hops and source-line-identified facts, with no fact reuse in a witness. 2Wiki uses official TRAIN supporting sentence indices. MultiHop uses the repository deterministic TRAIN question partition and corpus-verified fact quotes with URL/date/span identity. Official held-out question/ID overlaps and prior recorded IDs are excluded. Document co-occurrence edges are never turned into factual predicates.

Train/validation questions and complete fact families are disjoint. Exact input duplicates and label mismatches: zero. All retained states/options passed pinned Laya SDK packing and target permutation checks during construction; six final source/split samples also passed after sealing. Seven focused construction tests pass. There was no training or inference. No full rebuild/retrieval benchmark was run.

Source question categories include MetaQA 1/2/3-hop compositions, 2Wiki compositional/inference/comparison/bridge-comparison, and MultiHop inference/comparison/temporal. Null cases remain in a separate unlabelled cache audit, outside V1 supervision. This teaches evidence selection, not an operation executor or universal reasoning. Labels follow supplied TRAIN annotations, not exhaustive alternative proof adjudication. Oracle-complete candidates are a curriculum, not realistic retrieval recall. Background KB facts/articles may be shared between splits. Generalization requires future testing.

Use source-balanced weights from the manifest rather than duplicating records. Packing budgets are in provenance (`head_max_len=256`, variable `max_len`); many full-evidence records exceed 512 tokens. `source_hashes.json` holds exact input paths/hashes. Files stay ignored locally; nothing is uploaded. MetaQA metadata: CC BY 3.0; 2Wiki repository: Apache 2.0 with Wikipedia text conditions separate; MultiHop README: ODC-BY, with news source text rights separate. No redistribution claim.

Recreate from raw local TRAIN sources using `scripts/build_combined_planner_dataset.py`, then seal with `scripts/finalize_combined_planner_v1.py`. The finalizer can be rerun cheaply on the completed cache. Optional older heldout artifacts are not part of this V1. Production defaults/checkpoints are untouched.
