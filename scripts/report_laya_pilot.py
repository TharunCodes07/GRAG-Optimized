"""Audit grounded training splits and package small pilot results for review."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

from laya_path_pilot import ROOT, HELD_RELATIONS, HELD_COMPOSITIONS, write_json


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--kb", type=Path, required=True)
    p.add_argument("--run", type=Path, default=ROOT / "artifacts/cache/laya/run")
    p.add_argument("--out", type=Path, default=ROOT / "docs/laya_path_pilot_metrics.json")
    args = p.parse_args()
    groups = {g: [json.loads(s) for s in (args.run / f"{g}.jsonl").read_text(encoding="utf8").splitlines()]
              for g in ("train", "composition_dev", "schema_dev")}
    lines = args.kb.read_text(encoding="utf8").splitlines()
    for group, rows in groups.items():
        for row in rows:
            meta = row["metadata"]
            current = meta["seed"]
            plan = tuple(tuple(s) for s in meta["plan"])
            for (rel, direction), line in zip(plan, meta["source_kb_lines_zero_based"], strict=True):
                a, r, b = lines[line].split("|")
                assert r == rel
                source, target = (a, b) if direction == "out" else (b, a)
                assert current == source
                current = target
            if group == "train":
                assert not any(r in HELD_RELATIONS for r, d in plan)
                assert not any(plan[i:i + 2] in HELD_COMPOSITIONS for i in range(len(plan) - 1))
    train_seeds = {r["metadata"]["seed"] for r in groups["train"]}
    assert not train_seeds & {r["metadata"]["seed"] for r in groups["composition_dev"] + groups["schema_dev"]}
    names = ["dataset_manifest", "environment", "model", "train_config", "training", "head_change_check",
             "pilot", "before", "trained", "schema_library_before", "schema_library_after",
             "schema_organization_before", "schema_organization_after", "native_dev", "packing_example"]
    result = {name: json.loads((args.run / f"{name}.json").read_text(encoding="utf8")) for name in names}
    earlier = args.run / "native_dev_no_repeated_relations.json"
    if earlier.exists():
        result["native_dev_no_repeated_relations"] = json.loads(earlier.read_text(encoding="utf8"))
    result["audit"] = {"grounded_path_provenance_checked": sum(len(r) for r in groups.values()),
        "train_dev_seed_overlap": 0, "training_positive_held_relation_overlap": 0,
        "training_held_composition_overlap": 0,
        "native_schema_holdout_caveat": "held target relations do occur as distractor options in training; entire unseen schemas are separate fictional fixtures",
        "no_benchmark_test_questions_used": True,
        "no_gold_test_inputs": True,
        "artifact_sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in args.run.glob("*.jsonl")},
        "limitations": ["generated tasks, not real QA", "one factual KB domain", "unseen schemas are fictional authored fixtures",
                        "no matched corrected-baseline QA, no measured capsule benefit", "one fixed head-only training budget; no impossibility claim"]}
    result["gate"] = {"verdict": "BACK-OFF", "reason": "No held-out learning improvement; natural development symbolic quality well below cheap trained planner; document factual-relation grounding absent.",
        "corrected_baseline_em_retention": None, "corrected_baseline_f1_retention": None,
        "total_qa_speedup": None, "capsule_contribution": None,
        "training_runs": 1, "llm_generation_calls": 0, "external_paid_api_calls": 0,
        "quantization_runs": 0, "full_finetune_runs": 0, "vega_runs": 0}
    write_json(args.out, result)
    print(json.dumps({"output": str(args.out), "audit": "passed", "bytes": args.out.stat().st_size}))


if __name__ == "__main__":
    main()
