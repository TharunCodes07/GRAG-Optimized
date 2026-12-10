# Documentation

Start with [`laya_system.md`](laya_system.md) — the single clean system note:
how it works, why it works, and the results vs Microsoft GraphRAG (with
mermaid diagrams).

## Layout

| Path | What |
|---|---|
| [`laya_system.md`](laya_system.md) | **Main note.** System overview, stage-by-stage flow, delivery-vs-reading diagnosis, and full results vs MS-GraphRAG. |
| [`capsule_size_ablation/`](capsule_size_ablation/) | The capsule-size ablation study: design, findings, the LAYA routing audit + null-plan fix, and the MS baseline status/comparison. |
| [`final_project/`](final_project/) | Full project report (capsule algorithm, results + evidence, optimized results) with figures. See also `final_project.zip`. |
| `laya_followup_*` | LAYA follow-up experiment report + charts. |
| `laya_mixed_*` | LAYA mixed-reasoning experiment report + charts. |
| `laya_path_pilot_*` | LAYA path-pilot experiment report + charts. |
| `laya_document_transfer_*` | LAYA document-transfer experiment report + chart. |
| `capsule_size_study_test_results.md` | Locked test-sweep results for the promoted capsule-size candidates. |

## Reading order

1. `laya_system.md` — the system and the numbers.
2. `capsule_size_ablation/laya_audit_and_fix.md` — the routing diagnosis, the
   null-plan root cause, and the accuracy push (pool width, 24k budget, repair
   reader) with the full MS comparison table.
3. `final_project/` — the complete project report when you want the depth.
