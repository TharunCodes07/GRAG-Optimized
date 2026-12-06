# Finalized LAYA experiments

The finalized research snapshot includes the trained dynamic relationship-path selector and the later mixed evidence-selector experiment. LAYA remains opt-in: the experiments do not establish a general document-QA improvement.

## Checkpoints and interpretation

- **Relationship-path selector:** `0d03dbe`, with document transfer audited in `927cc7d`. Use the selected `adapter_best.safetensors` delta with the pinned base, merged adapters and BF16 inference. The existing local artifact is in the `t3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup/run` worktree directory. See [training and inference protocol](laya_followup_report.md) for base revision, configuration, measured gains and limitations.
- **Mixed evidence selector:** `6549282`, based on the V1 dataset in `b4d34f9`. Preserved for reproducibility, not selected as the recommended checkpoint. Repeated passage references expose the correct option, invalidating the perfect validation score as evidence of generalization. See [mixed-data findings](laya_mixed_report.md).
- **Document transfer:** the relationship-path model also failed the declared cross-dataset quality target. See [transfer findings](laya_document_transfer_report.md). Native MetaQA results must not be represented as natural document-QA results.

No further integer quantization is selected. Runtime defaults retain the shared retrieval framework. The model cache and local datasets are intentionally excluded from Git; setup and training scripts plus compact reports are versioned. Reproduction needs the pinned base and trained delta, not just a Git checkout.

## Finalization checks

On 2026-12-06, the combined snapshot passed the complete Python test suite: **102 passed, 3 skipped** in the existing LAYA environment. The skips are optional-dependency tests. The isolated finalization checkout preserves all edits in the user's original checkout. The pre-existing semantic framework and experiment commits are retained in order rather than rewriting published history.

## Capsule-generation study

The subsequent study changes capsule generation while keeping the planner and downstream retrieval settings fixed. All evaluated traversal is capsule-restricted. Baseline and full-graph comparisons are outside its scope. Changed capsule membership invalidates prior R-GCN exports, so those exports cannot be reused in this study.
