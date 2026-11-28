"""Frozen transfer check on authored fictional graph fixtures, never real QA.

Entire schemas and question construction are absent from native-KB training.
These controlled tasks check the dynamic-option interface; they do not stand in
for retrieval/answer quality on document corpora or another factual domain.
"""
from __future__ import annotations
import argparse
import gc
import json
from pathlib import Path
import random
import time

from laya_path_pilot import (NativeKB, ROOT, make_request, write_json, load_model,
                             evaluate, describe, packing_example)

SCHEMAS = {
    "library": {
        "authored_by": ("book", "author", "authors", "books authored by"),
        "published_by": ("book", "publisher", "publishers", "books published by"),
        "headquartered_in": ("publisher", "city", "headquarter cities", "publishers headquartered in"),
        "born_in": ("author", "city", "birth cities", "authors born in"),
    },
    "organization": {
        "employed_by": ("person", "company", "employers", "employees"),
        "managed_by": ("person", "manager", "managers", "people managed by"),
        "based_in": ("company", "city", "office cities", "companies based in"),
        "makes": ("company", "product", "products", "companies making"),
    },
}


def fixture(folder, name):
    """Explicit synthetic triples, with a persisted source file/line provenance."""
    lines = []
    for i in range(24):
        if name == "library":
            lines += [f"Novel {i}|authored_by|Author {i % 8}",
                      f"Novel {i}|published_by|Press {i % 4}"]
        else:
            lines += [f"Person {i}|employed_by|Firm {i % 6}",
                      f"Person {i}|managed_by|Manager {i % 4}"]
    if name == "library":
        lines += [f"Press {i}|headquartered_in|Town {i % 3}" for i in range(4)]
        lines += [f"Author {i}|born_in|Town {i % 3}" for i in range(8)]
    else:
        lines += [f"Firm {i}|based_in|City {i % 3}" for i in range(6)]
        lines += [f"Firm {i}|makes|Product {i % 4}" for i in range(6)]
    path = folder / f"{name}_fictional_kb.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf8")
    return NativeKB(path, SCHEMAS[name])


def tasks(kb, n=120):
    rng = random.Random(71030)
    result, seen = [], set()
    for attempt in range(20000):
        seed = rng.choice(kb.names)
        node, plan, sources = seed, [], []
        for _ in range(rng.choice((1, 2, 3))):
            steps = [s for s in sorted(kb.adj[node]) if not plan or s[0] != plan[-1][0]]
            if not steps:
                break
            step = rng.choice(steps)
            node, line = rng.choice(kb.adj[node][step])
            plan.append(step)
            sources.append(line)
        plan = tuple(plan)
        if not plan or (seed, plan) in seen:
            continue
        seen.add((seed, plan))
        # These construction templates never occur in training.
        question = f"From [{seed}], follow this chain: {describe(plan, kb.schema)}. Return the final entities."
        candidates, counts = kb.candidates(question, seed)
        target = plan if plan in candidates else None
        if target and rng.random() < 0.15:
            candidates.remove(target)
            target = None
        row, mapping = make_request(question, candidates, rng, kb.schema)
        row.update(expected={"path": next(k for k, p in mapping.items() if p == target)},
                   metadata={"seed": seed, "candidate_map": mapping, "kb_sha256": kb.sha256,
                             "source_kb_lines_zero_based": sources, "plan": plan, **counts})
        result.append(row)
        if len(result) == n:
            return result
    raise RuntimeError("not enough unique fixture tasks")


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--run", type=Path, default=ROOT / "artifacts/cache/laya/run")
    p.add_argument("--base", type=Path, default=ROOT / "artifacts/cache/laya/base")
    args = p.parse_args()
    import torch
    from safetensors.torch import load_file
    torch.set_num_threads(4)
    datasets = {}
    for name in SCHEMAS:
        kb = fixture(args.run / "fixtures", name)
        rows = tasks(kb)
        datasets[name] = kb, rows
        write_json(args.run / "fixtures" / f"{name}_schema.json", SCHEMAS[name])
        (args.run / "fixtures" / f"{name}_dev.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf8")
    model, tok, cfg = load_model(args.base)
    try:
        write_json(args.run / "packing_example.json", packing_example(tok, datasets["library"][1][0]))
        for name, (kb, rows) in datasets.items():
            evaluate(model, tok, {name: rows}, kb, args.run, f"schema_{name}_before")
        head = load_file(str(args.run / "head.safetensors"), device="cuda")
        missing, unexpected = model.load_state_dict(head, strict=False)
        assert not unexpected and all(k.startswith("encoder.") for k in missing)
        for name, (kb, rows) in datasets.items():
            evaluate(model, tok, {name: rows}, kb, args.run, f"schema_{name}_after")
    finally:
        del model
        if "head" in locals():
            del head
        gc.collect()
        torch.cuda.empty_cache()
        print(json.dumps({"event": "unloaded", "allocated_mib": torch.cuda.memory_allocated() / 2**20}), flush=True)


if __name__ == "__main__":
    main()
