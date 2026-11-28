"""Opt-in, bounded CUDA head-only Laya pilot; never imported by production.

Only the native KB is read. No benchmark QA, hop labels, or supporting facts
enter task generation. Generated questions are a feasibility diagnostic, not QA.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import asdict
import gc
import hashlib
import json
import os
from pathlib import Path
import random
import re
import sys
import time

for _name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_name] = "4"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["USE_TF"] = "0"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MODEL_REVISION = "246177e5cb70334c9831c0730864a93c836aac8f"
SOURCE_REVISION = "309f865eb2373ffaf1b9e375f30496841492d7b0"
ROLES = {
    "directed_by": ("film", "director", "directors", "films directed by"),
    "written_by": ("film", "writer", "writers", "films written by"),
    "starred_actors": ("film", "actor", "actors", "films starring"),
    "in_language": ("film", "language", "languages", "films in the language"),
    "has_genre": ("film", "genre", "genres", "films in the genre"),
    "has_tags": ("film", "tag", "tags", "films with the tag"),
    "release_year": ("film", "year", "release years", "films released in"),
}
HELD_RELATIONS = {"has_genre", "has_tags", "release_year"}
HELD_COMPOSITIONS = {
    (("starred_actors", "in"), ("directed_by", "out")),
    (("directed_by", "in"), ("written_by", "out")),
}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding="utf8")


def describe(plan, schema=ROLES):
    return " -> ".join(schema[r][2 if d == "out" else 3] for r, d in plan)


def words(text):
    return set(re.findall(r"[a-z]+", text.lower())) - {
        "the", "in", "of", "by", "for", "which", "find", "are", "what", "from",
        "with", "then", "starting", "take", "associated", "give", "me", "and",
    }


def lexical_score(question, plan, schema=ROLES):
    # Candidate screening is deliberately cheap, question-only and gold-free.
    q = words(re.sub(r"\[[^]]+\]", "", question))
    p = words(describe(plan, schema))
    return len(q & p) / max(1, len(q | p))


class NativeKB:
    def __init__(self, path, schema=ROLES, *, allow_repeated_relations=False):
        self.schema = schema
        self.allow_repeated_relations = allow_repeated_relations
        self.path = Path(path)
        raw = self.path.read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.adj = defaultdict(lambda: defaultdict(list))
        self.types = defaultdict(set)
        self.edge_count = 0
        for line_no, line in enumerate(raw.decode("utf8").splitlines()):
            source, rel, target = line.split("|")
            if rel not in schema:
                continue
            a, b, *_ = schema[rel]
            self.types[source].add(a)
            self.types[target].add(b)
            self.adj[source][(rel, "out")].append((target, line_no))
            self.adj[target][(rel, "in")].append((source, line_no))
            self.edge_count += 1
        self.names = sorted(self.adj)

    def candidates(self, question, seed, limit=7):
        """Schema-valid options, no gold, no QA metadata, no endpoint search.

        The caller links a seed from the question. All types attached to that
        seed by the indexed KB are considered. At most 3 hops, 256 schema states.
        """
        pool = []
        queue = [(t, ()) for t in sorted(self.types.get(seed, ()))]
        work = 0
        while queue and work < 256:
            current_type, plan = queue.pop(0)
            work += 1
            if plan:
                pool.append(plan)
            if len(plan) == 3:
                continue
            for rel, (a, b, *_) in sorted(self.schema.items()):
                for direction, src, dst in (("out", a, b), ("in", b, a)):
                    step = (rel, direction)
                    if src != current_type:
                        continue
                    if plan and plan[-1][0] == rel and not self.allow_repeated_relations:
                        continue
                    queue.append((dst, plan + (step,)))
        pool = sorted(set(pool), key=lambda p: (-lexical_score(question, p, self.schema), len(p), p))
        # A depth-balanced shortlist avoids fixing question depth from gold.
        chosen = []
        for depth in (1, 2, 3):
            chosen.extend([p for p in pool if len(p) == depth][:2])
        chosen = sorted(set(chosen), key=lambda p: (-lexical_score(question, p, self.schema), len(p), p))
        for plan in pool:
            if len(chosen) >= limit:
                break
            if plan not in chosen:
                chosen.append(plan)
        return chosen[:limit], {"schema_states": work, "schema_plans": len(pool)}

    def execute(self, seed, plan, max_edges=5000, allowed_lines=None):
        frontier = {seed}
        touched = 0
        truncated = False
        for step in plan:
            after = set()
            for node in sorted(frontier):
                for target, line in self.adj.get(node, {}).get(tuple(step), ()):
                    touched += 1
                    if touched > max_edges:
                        truncated = True
                        break
                    if allowed_lines is None or line in allowed_lines:
                        after.add(target)
                if truncated:
                    break
            frontier = after
            if truncated:
                break
        return sorted(frontier - {seed}), {"edge_visits": touched, "truncated": truncated}


def make_request(question, options, rng, schema=ROLES):
    options = list(options) + [None]
    rng.shuffle(options)
    criteria, mapping = {}, {}
    for i, plan in enumerate(options):
        label = f"c{i}"
        criteria[label] = describe(plan, schema) if plan is not None else "none: no supplied path answers the question"
        mapping[label] = plan
    return {"state": question, "questions": {"path": {
        "type": "choice", "instructions": "Select the directed graph path answering the question. Follow arrows in order. Choose none if no path fits.",
        "criteria": criteria,
    }}}, mapping


def generate(kb, out, train_n=960, dev_n=120):
    rng = random.Random(71029)
    groups = {"train": [], "composition_dev": [], "schema_dev": []}
    seen = set()
    attempts, coverage_misses = 0, 0
    while any(len(rows) < (train_n if g == "train" else dev_n) for g, rows in groups.items()):
        attempts += 1
        if attempts > 100000:
            raise RuntimeError("not enough unique grounded tasks")
        seed = rng.choice(kb.names)
        node, plan, sources = seed, [], []
        for _ in range(rng.choice((1, 2, 3))):
            options = [step for step in sorted(kb.adj[node]) if not plan or step[0] != plan[-1][0]]
            if not options:
                break
            step = rng.choice(options)
            node, line = rng.choice(kb.adj[node][step])
            plan.append(step)
            sources.append(line)
        if not plan:
            continue
        plan = tuple(plan)
        if any(r in HELD_RELATIONS for r, _ in plan):
            group = "schema_dev"
        elif any(tuple(plan[i:i + 2]) in HELD_COMPOSITIONS for i in range(len(plan) - 1)):
            group = "composition_dev"
        else:
            group = "train"
        if len(groups[group]) >= (train_n if group == "train" else dev_n):
            continue
        # Entire seed identities are disjoint between train/dev, in addition to
        # relation/composition and question-construction-template holdouts.
        bucket = int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16) % 5
        if (group == "train") != (bucket != 0):
            continue
        roles = [ROLES[r][2 if d == "out" else 3] for r, d in plan]
        if group == "train":
            nested = " of the ".join(reversed(roles))
            question = rng.choice((f"Find the {nested} of [{seed}].", f"Give me the {nested} of [{seed}].", f"Which {nested} of [{seed}] are there?"))
        else:
            chain = ", then ".join(roles)
            question = f"Starting from [{seed}], take {chain}. What do you reach?"
        key = (seed, plan)
        if key in seen:
            continue
        seen.add(key)
        candidates, counters = kb.candidates(question, seed)
        missing = plan not in candidates
        coverage_misses += missing
        # Include realistic abstention cases by occasionally removing the valid
        # candidate. No gold is ever injected into a shortlist.
        if not missing and rng.random() < 0.15:
            candidates.remove(plan)
            missing = True
        request, mapping = make_request(question, candidates, rng)
        correct = next(k for k, p in mapping.items() if (p is None if missing else p == plan))
        request.update(expected={"path": correct}, metadata={
            "group": group, "seed": seed, "plan": plan,
            "source_kb_lines_zero_based": sources, "kb_sha256": kb.sha256,
            "candidate_map": mapping, "candidate_recall": not missing,
            "abstain_target": missing, **counters,
        })
        groups[group].append(request)
    for group, rows in groups.items():
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{group}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf8")
    summary = {"counts": {g: len(r) for g, r in groups.items()}, "attempts": attempts,
               "shortlist_misses_before_abstention": coverage_misses, "kb_sha256": kb.sha256,
               "kb_edges": kb.edge_count, "kb_nodes": len(kb.names),
               "held_relations": sorted(HELD_RELATIONS), "held_compositions": list(HELD_COMPOSITIONS),
               "claim_boundary": "Generated native-KB feasibility tasks; relation subsets and compositions held out. One movie domain; not cross-domain QA."}
    write_json(out / "dataset_manifest.json", summary)
    return groups


def stats(values):
    import numpy as np
    return {"n": len(values), "mean": float(np.mean(values)), "p50": float(np.median(values)), "p95": float(np.percentile(values, 95))}


def load_model(base):
    import torch
    from laya.train import load_checkpoint
    t = time.perf_counter()
    model, tok, cfg = load_checkpoint(str(base))
    model.encoder.config.reference_compile = False
    model.to("cuda").eval()
    torch.cuda.synchronize()
    print(json.dumps({"event": "loaded", "seconds": time.perf_counter() - t}), flush=True)
    return model, tok, cfg


def packing_example(tok, row):
    """Save the exact model-visible text, IDs and masks for independent audit."""
    from laya.common import build_sequence, collate_items, QTYPES
    from laya.train import to_internal
    q = to_internal("path", row["questions"]["path"])
    ids, markers, option_stats, truncation = build_sequence(tok, row["state"], q,
        max_len=512, head_max_len=256, return_stats=True, return_truncation_stats=True)
    batch = collate_items([[{"ids": ids, "markers": markers, "qtype": QTYPES["choice"]}]], tok.pad_token_id)
    return {"state": row["state"], "question": row["questions"]["path"],
            "input_ids": ids, "decoded_input": tok.decode(ids), "marker_positions": markers,
            "attention_mask": batch["attention_mask"].tolist(),
            "marker_mask": batch["marker_mask"].tolist(),
            "option_stats": option_stats, "truncation": truncation,
            "layout": "[CLS] choice question: instructions [SEP] [MASK] option ... [SEP] state [SEP]"}


def infer(model, tok, row, max_len=512, head_max_len=256):
    import torch
    from laya.common import build_sequence, collate_items, QTYPES
    from laya.train import to_internal
    t = time.perf_counter()
    q = to_internal("path", row["questions"]["path"])
    ids, markers, option_stats, trunc = build_sequence(tok, row["state"], q, max_len=max_len,
        head_max_len=head_max_len, return_stats=True, return_truncation_stats=True)
    if option_stats["options_distinct"] != option_stats["options"] or trunc["truncated"]:
        raise ValueError(f"unsafe packing: {option_stats}, {trunc}")
    item = {"ids": ids, "markers": markers, "qtype": QTYPES["choice"], "target": [1 / len(markers)] * len(markers)}
    batch = collate_items([[item]], tok.pad_token_id)
    args = [batch[k].to("cuda") for k in ("input_ids", "attention_mask", "marker_pos", "marker_mask", "qtype")]
    torch.cuda.synchronize()
    packed = time.perf_counter()
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
        logits, _ = model(*args)
    torch.cuda.synchronize()
    inferred = time.perf_counter()
    index = int(logits[0].argmax().item())
    prediction = list(row["questions"]["path"]["criteria"])[index]
    return prediction, {"packing_ms": (packed - t) * 1000, "inference_ms": (inferred - packed) * 1000,
                        "planner_ms": (time.perf_counter() - t) * 1000,
                        "tokens": len(ids), "options": len(markers), "forward_calls": 1,
                        "option_stats": option_stats, "truncation": trunc}


def evaluate(model, tok, groups, kb, out, label, limit=None):
    import torch
    import psutil
    for row in list(groups.values())[0][:4]:
        infer(model, tok, row)
    torch.cuda.reset_peak_memory_stats()
    result, raw = {}, []
    for group, rows in groups.items():
        measured = []
        for row_index, row in enumerate(rows[:limit]):
            cpu_t = time.process_time()
            total_t = time.perf_counter()
            meta = row["metadata"]
            candidates, counts = kb.candidates(row["state"], meta["seed"])
            # Repack newly generated options and shuffle IDs on each request.
            # Offline omission fixtures are a supplied-candidate intervention,
            # specified without reading the expected choice here.
            supplied = {tuple(tuple(s) for s in p) for p in meta["candidate_map"].values() if p}
            candidates = [p for p in candidates if p in supplied]
            request, mapping = make_request(row["state"], candidates, random.Random(71029 + row_index), kb.schema)
            candidate_ms = (time.perf_counter() - total_t) * 1000
            prediction, usage = infer(model, tok, request)
            # Gold-free execution: use ONLY the chosen dynamically supplied path.
            chosen = mapping[prediction]
            execution_t = time.perf_counter()
            endpoints, work = kb.execute(meta["seed"], chosen) if chosen else ([], {"edge_visits": 0, "truncated": False})
            execution_ms = (time.perf_counter() - execution_t) * 1000
            total_ms = (time.perf_counter() - total_t) * 1000
            cpu_ms = (time.process_time() - cpu_t) * 1000
            # Below is scoring only. These answers never enter planner inputs.
            gold_plan = meta["candidate_map"][row["expected"]["path"]]
            gold_plan = tuple(tuple(s) for s in gold_plan) if gold_plan else None
            expected = next(k for k, p in mapping.items() if p == gold_plan)
            gold_endpoints, _ = kb.execute(meta["seed"], gold_plan) if gold_plan else ([], {})
            lexical_t = time.perf_counter()
            lex = max((k for k, p in mapping.items() if p),
                      key=lambda k: lexical_score(row["state"], mapping[k], kb.schema), default=None)
            lexical_ms = (time.perf_counter() - lexical_t) * 1000
            measured.append({"correct": prediction == expected, "abstain_target": gold_plan is None,
                             "lexical_correct": lex == expected, "endpoint_exact_match": endpoints == gold_endpoints,
                             "candidate_ms": candidate_ms, "execution_ms": execution_ms, "total_ms": total_ms,
                             "cpu_ms": cpu_ms, "lexical_ms": lexical_ms, **usage, **work})
            raw.append({"group": group, "question": row["state"], "predicted": prediction, "expected": expected, **measured[-1]})
        result[group] = {
            "n": len(measured), "candidate_accuracy": sum(r["correct"] for r in measured) / len(measured),
            "lexical_candidate_accuracy": sum(r["lexical_correct"] for r in measured) / len(measured),
            "synthetic_endpoint_em": sum(r["endpoint_exact_match"] for r in measured) / len(measured),
            "abstain_targets": sum(r["abstain_target"] for r in measured),
            "accuracy_on_answerable": sum(r["correct"] for r in measured if not r["abstain_target"]) / max(1, sum(not r["abstain_target"] for r in measured)),
            "accuracy_on_abstain": sum(r["correct"] for r in measured if r["abstain_target"]) / max(1, sum(r["abstain_target"] for r in measured)),
            **{key: stats([r[key] for r in measured]) for key in (
                "packing_ms", "inference_ms", "planner_ms", "candidate_ms", "execution_ms", "total_ms", "cpu_ms", "tokens", "edge_visits", "lexical_ms")},
        }
        print(json.dumps({"event": "evaluation", "label": label, "group": group, "accuracy": result[group]["candidate_accuracy"], "total_ms": result[group]["total_ms"]}), flush=True)
    result["resources"] = {"cuda_allocated_peak_mib": torch.cuda.max_memory_allocated() / 2**20,
        "cuda_reserved_peak_mib": torch.cuda.max_memory_reserved() / 2**20,
        "process_rss_mib": psutil.Process().memory_info().rss / 2**20,
        "available_host_mib": psutil.virtual_memory().available / 2**20}
    write_json(out / f"{label}.json", result)
    (out / f"{label}_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in raw), encoding="utf8")
    return result


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--kb", type=Path, required=True)
    p.add_argument("--out", type=Path, default=ROOT / "artifacts/cache/laya/run")
    p.add_argument("--base", type=Path, default=ROOT / "artifacts/cache/laya/base")
    p.add_argument("--stage", choices=("prepare", "pilot", "train"), required=True)
    p.add_argument("--epochs", type=int, default=2)
    args = p.parse_args()
    kb = NativeKB(args.kb)
    if args.stage == "prepare":
        generate(kb, args.out)
        return
    groups = {g: [json.loads(s) for s in (args.out / f"{g}.jsonl").read_text().splitlines()]
              for g in ("train", "composition_dev", "schema_dev")}
    import torch
    import psutil
    import platform
    import importlib.metadata as md
    torch.set_num_threads(4)
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required; no silent CPU fallback")
    write_json(args.out / "environment.json", {"python": sys.version, "platform": platform.platform(),
        "gpu": torch.cuda.get_device_name(), "torch_cuda": torch.version.cuda,
        "packages": {n: md.version(n) for n in ("torch", "transformers", "laya", "Pillow", "safetensors")},
        "model": "convaiinnovations/laya", "revision": MODEL_REVISION, "source_revision": SOURCE_REVISION,
        "backend": "PyTorch eager SDPA, fp32 weights + CUDA fp16 autocast, compile disabled",
        "available_host_mib_before": psutil.virtual_memory().available / 2**20})
    model, tok, cfg = load_model(args.base)
    write_json(args.out / "model.json", {"parameters": sum(p.numel() for p in model.parameters()),
        "encoder_parameters": sum(p.numel() for p in model.encoder.parameters()), "config": cfg,
        "effective_max_len": 512, "effective_head_max_len": 256})
    try:
        if args.stage == "pilot":
            evaluate(model, tok, groups, kb, args.out, "pilot", limit=32)
            return
        evaluate(model, tok, groups, kb, args.out, "before")
        # Frozen head-only training. The encoder sees no gradients or weight updates.
        from laya.train import items_from_rows, TrainConfig, train_model
        from safetensors.torch import save_file
        items, skipped = items_from_rows(tok, groups["train"], 512, 256)
        config = TrainConfig(epochs=args.epochs, micro_batch=1, grad_accum=16,
            freeze_encoder=True, head_lr=1e-4, loss="soft-ce", shuffle_options=("choice",),
            max_len=512, head_max_len=256, amp=True, gradient_checkpointing=False,
            seed=71029, log_every=100)
        write_json(args.out / "train_config.json", {**asdict(config), "items": len(items), "skipped": skipped,
            "optimizer_updates": args.epochs * ((len(items) + 15) // 16),
            "bounded_budget": "one run, <=2 epochs, 960 tasks, no hyperparameter search"})
        # A byte-level encoder fingerprint before/after is too expensive on a
        # shared laptop. requires_grad=False and optimizer parameter exclusion
        # are asserted; a sample of encoder parameters is checked exactly.
        encoder_sample = [p.flatten()[:128].detach().cpu().clone() for p in model.encoder.parameters()]
        started = time.perf_counter()
        torch.cuda.reset_peak_memory_stats()
        losses = train_model(model, tok, items, config, torch.device("cuda"), 512, 256)
        torch.cuda.synchronize()
        assert all(not p.requires_grad for p in model.encoder.parameters())
        assert all(torch.equal(before, p.flatten()[:128].detach().cpu()) for before, p in zip(encoder_sample, model.encoder.parameters()))
        write_json(args.out / "training.json", {"seconds": time.perf_counter() - started, "losses": losses,
            "trainable_parameters": sum(p.numel() for p in model.parameters() if p.requires_grad),
            "encoder_frozen_assertion": True, "sampled_encoder_unchanged": True,
            "cuda_peak_mib": torch.cuda.max_memory_allocated() / 2**20,
            "cuda_reserved_peak_mib": torch.cuda.max_memory_reserved() / 2**20})
        save_file({k: v.detach().cpu().contiguous() for k, v in model.state_dict().items() if not k.startswith("encoder.")}, str(args.out / "head.safetensors"))
        evaluate(model, tok, groups, kb, args.out, "trained")
    finally:
        del model
        gc.collect()
        torch.cuda.empty_cache()
        print(json.dumps({"event": "unloaded", "cuda_allocated_mib": torch.cuda.memory_allocated() / 2**20}), flush=True)


if __name__ == "__main__":
    main()
