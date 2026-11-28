"""Natural-question development diagnostic, not corrected-baseline QA study.

Compare frozen candidate selectors with the existing cheap planner over the
same read-only native KB. Answers/hop paths are scoring-only. No generation,
capsules, or test split is used, and no answer-accuracy retention claim follows.
"""
from __future__ import annotations
import argparse
import gc
import json
from pathlib import Path
import random
import re
import time

from laya_path_pilot import (ROOT, NativeKB, make_request, infer, load_model,
                             lexical_score, stats, write_json)


def score(predicted, gold):
    p = {s.strip().casefold() for s in predicted}
    g = {s.strip().casefold() for s in gold}
    f1 = 2 * len(p & g) / (len(p) + len(g)) if p or g else 1.0
    return {"em": float(p == g), "f1": f1}


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--kb", type=Path, required=True)
    p.add_argument("--run", type=Path, default=ROOT / "artifacts/cache/laya/run")
    p.add_argument("--base", type=Path, default=ROOT / "artifacts/cache/laya/base")
    p.add_argument("--per-hop", type=int, default=20)
    args = p.parse_args()
    import torch
    from safetensors.torch import load_file
    from src.optimized_grag.models.relation_plan import RelationPlanModel
    torch.set_num_threads(4)
    # Inverse repeats can express genuine co-actor/co-author queries, so this
    # natural QA diagnostic includes them even though the controlled training
    # fixture sampled only non-repeating walks. No retraining or test tuning.
    kb = NativeKB(args.kb, allow_repeated_relations=True)
    samples = []
    for hop in (1, 2, 3):
        path = args.kb.parent / f"{hop}-hop/vanilla/qa_dev.txt"
        lines = path.read_text(encoding="utf8").splitlines()
        indices = random.Random(71031 + hop).sample(range(len(lines)), args.per_hop)
        for index in indices:
            question, answers = lines[index].split("\t", 1)
            samples.append({"id": f"metaqa:{hop}-hop:vanilla:dev:{index}", "question": question,
                            "answers_for_scoring_only": answers.split("|"), "group_for_scoring_only": f"{hop}-hop"})
    write_json(args.run / "native_dev_sample.json", samples)
    legacy = RelationPlanModel(ROOT / "artifacts/models/relation_plan_v6")
    model, tok, cfg = load_model(args.base)
    raw = []
    try:
        for sample in samples[:4]:
            seed = re.search(r"\[([^]]+)\]", sample["question"]).group(1)
            candidates, _ = kb.candidates(sample["question"], seed)
            request, _ = make_request(sample["question"], candidates, random.Random(1))
            infer(model, tok, request)
        for condition in ("pretrained", "head_tuned", "legacy_classifier", "lexical"):
            if condition == "head_tuned":
                head = load_file(str(args.run / "head.safetensors"), device="cuda")
                missing, unexpected = model.load_state_dict(head, strict=False)
                assert not unexpected and all(k.startswith("encoder.") for k in missing)
                del head
            for i, sample in enumerate(samples):
                cpu_t, t = time.process_time(), time.perf_counter()
                # Only question + indexed KB can affect planning/execution.
                question = sample["question"]
                match = re.search(r"\[([^]]+)\]", question)
                seed = match.group(1) if match else ""
                usage = {"forward_calls": 0}
                if condition == "legacy_classifier":
                    predicted = legacy.predict(question, 1)
                    plan = tuple((r.lower(), d) for r, d in predicted[0][0]) if predicted else None
                    counts = {"schema_states": 0, "schema_plans": 0}
                else:
                    candidates, counts = kb.candidates(question, seed)
                    request, mapping = make_request(question, candidates, random.Random(71031 + i))
                    if condition == "lexical":
                        plan = max(candidates, key=lambda p: lexical_score(question, p), default=None)
                    else:
                        label, usage = infer(model, tok, request)
                        plan = mapping[label]
                chosen_t = time.perf_counter()
                endpoints, work = kb.execute(seed, plan) if plan else ([], {"edge_visits": 0, "truncated": False})
                total_ms = (time.perf_counter() - t) * 1000
                cpu_ms = (time.process_time() - cpu_t) * 1000
                # Gold is first consulted after model/graph execution and clocks.
                scored = score(endpoints, sample["answers_for_scoring_only"])
                raw.append({"id": sample["id"], "group": sample["group_for_scoring_only"], "condition": condition,
                            "chosen_plan": plan, "abstained": plan is None, "total_ms": total_ms,
                            "cpu_ms": cpu_ms, "selection_ms": (chosen_t - t) * 1000,
                            "llm_calls": 0, "fallback_calls": 0, **scored, **work, **counts, **usage})
            print(json.dumps({"event": "natural_dev", "condition": condition,
                "f1": sum(r["f1"] for r in raw if r["condition"] == condition) / len(samples)}), flush=True)
        summary = {"claim_boundary": "Symbolic endpoint development gate; NOT corrected hybrid baseline, LLM QA, test accuracy or capsule attribution.",
                   "allow_repeated_relations": True,
                   "conditions": {}}
        for condition in ("pretrained", "head_tuned", "legacy_classifier", "lexical"):
            summary["conditions"][condition] = {}
            for group in ("all", "1-hop", "2-hop", "3-hop"):
                rows = [r for r in raw if r["condition"] == condition and (group == "all" or r["group"] == group)]
                summary["conditions"][condition][group] = {"n": len(rows),
                    **{metric: sum(r[metric] for r in rows) / len(rows) for metric in ("em", "f1", "abstained")},
                    **{metric: stats([r[metric] for r in rows]) for metric in ("total_ms", "cpu_ms", "edge_visits")}}
        write_json(args.run / "native_dev.json", summary)
        (args.run / "native_dev_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in raw), encoding="utf8")
    finally:
        del model
        gc.collect()
        torch.cuda.empty_cache()
        print(json.dumps({"event": "unloaded", "cuda_allocated_mib": torch.cuda.memory_allocated() / 2**20}), flush=True)


if __name__ == "__main__":
    main()
