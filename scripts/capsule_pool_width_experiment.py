"""Screen the LAYA candidate-pool width on DEV (the fix for the null-plan root cause).

scripts/laya_null_plan_diagnostic.py proved the 47 test null plans are NOT a model
failure: the gold path is in the FULL schema pool for all 47, but the planner's
top-13 lexical cap evicts it on 40/47, so LAYA (a 13-way choice) confidently
picks "none". This experiment widens that cap and re-predicts on DEV only, then
reads dev F1 via the frozen capsule harness (reference delivery arm) - so the
cap choice is dev-selected, not test-tuned.

Two stages:
  --stage preds   : GPU, pinned LAYA checkpoint; for each cap generate dev plans
  --stage read    : CPU; evaluate each cap's dev plans via the capsule harness
Run preds first (GPU), then read. Dev only; a test read of the winner is a
separate locked step.
"""
from __future__ import annotations
import argparse
import gc
import hashlib
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
from capsule_generation_ablation import execute

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
LAYA_CACHE = Path(r'C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/'
                  r't3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup')
OUT_DEFAULT = ROOT / 'artifacts/cache/capsule_pool_width'
DEFAULT_CAPS = '13,24,32,48,64'


def split_rows(data_root, split):
    """Rebuild the identical frozen sample rows (mirror of the size study:
    dev seed 61226; test seed 6122600 with historical exclusions)."""
    from capsule_size_study import samples
    if split == 'dev':
        return samples(Path(data_root), 'dev', 100, 61226)
    audit = json.loads((ROOT / 'docs/capsule_generation_history_audit.json').read_text(encoding='utf8'))
    return samples(Path(data_root), 'test', 100, 6122600, set(audit['historical_ids']))


def stage_preds(caps, data_root, out, laya_cache, split='dev'):
    import torch
    import laya_followup as followup
    from laya_followup import NativeKB, make_request, masked, packed, seed_of, KEYS, SEED
    torch.set_num_threads(4)
    kb = NativeKB(next(Path(data_root).rglob('kb.txt')), allow_repeated_relations=True)
    base = laya_cache / 'base'
    checkpoint = laya_cache / 'run' / 'adapter_best.safetensors'
    model, tok, _ = followup.load(base, training=False)
    followup.restore(model, checkpoint)
    followup.merge_adapters(model)
    model.to(dtype=torch.bfloat16).eval()

    rows = split_rows(data_root, split)
    for cap in caps:
        preds = {}
        outcap = out / f'preds_{split}_cap{cap}.json'
        if outcap.exists() and len(json.loads(outcap.read_text())['rows']) == len(rows):
            print(json.dumps(dict(event='preds_cached', split=split, cap=cap)), flush=True)
            continue
        for i, row in enumerate(rows):
            q = row['question']
            cands, _ = kb.candidates(q, seed_of(q), limit=cap)
            order_seed = SEED + int(hashlib.sha256(q.encode()).hexdigest()[:8], 16)
            request, mapping = make_request(masked(q), cands, random.Random(order_seed))
            b = packed(tok, [request])
            args = [b[k].to('cuda') for k in KEYS]
            with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
                z, _ = model(*args)
            p = z[0].float().softmax(-1)
            labels = list(mapping)
            argmax = int(p.argmax())
            plan = mapping[labels[argmax]]
            preds[row['id']] = dict(
                plan=[(r.upper(), d) for r, d in plan] if plan else None,
                confidence=float(p.max()), ms=(time.perf_counter()) * 1000, n_options=len(cands) + 1)
            del z, p, b, args
            if (i + 1) % 50 == 0:
                gc.collect()
                print(json.dumps(dict(event='preds_progress', cap=cap, done=i + 1, total=len(rows))), flush=True)
        outcap.write_text(json.dumps(dict(cap=cap, rows=preds), indent=1, default=str), encoding='utf8')
        nulls = sum(1 for v in preds.values() if not v['plan'])
        print(json.dumps(dict(event='preds_done', cap=cap, nulls=nulls, total=len(preds))), flush=True)
        del preds
        gc.collect()


def delivered_relations(graph, seed_id, allowed):
    """Distinct (REL, DIR) attached to the seed among delivered facts only."""
    steps = set()
    for eid in allowed:
        e = graph.edges[eid]
        if e.source_id == seed_id:
            steps.add((e.type, 'out'))
        elif e.target_id == seed_id:
            steps.add((e.type, 'in'))
    return steps


def graceful_execute(graph, seed_id, plan, allowed):
    """GRAG-style reader: never return the empty set. If LAYA abstained (null
    plan), traverse every single-step relation available on the seed from the
    delivered facts and union the endpoints. A wrong-but-reachable answer
    beats nothing (F1 0.0); the gold set still decides credit via score()."""
    if plan:
        return execute(graph, seed_id, plan, allowed)[0]
    pred = set()
    for rel, dirn in sorted(delivered_relations(graph, seed_id, allowed)):
        pred |= execute(graph, seed_id, [(rel, dirn)], allowed)[0]
    return {n for n in pred if n != seed_id}


def stage_read(caps, data_root, out, split='dev', use_fallback=False):
    from capsule_generation_ablation import LocalGraph, index_build, score, execute
    from capsule_size_study import PRIOR, allowed_edges
    from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig, _entity_id
    import re as _re

    bundle = MetaQADatasetAdapter(MetaQADatasetConfig(root=Path(data_root))).load(limit_eval_samples=1)
    graph = LocalGraph.from_nodes_edges(nodes=bundle.graph_nodes, edges=bundle.graph_edges)
    del bundle
    gc.collect()
    rows = split_rows(data_root, split)

    # Reference delivery arm (seed 42) - stable delivery, so the cap is isolated.
    pkl = PRIOR / 'build_reference_42.pkl'
    import pickle
    result = pickle.loads(pkl.read_bytes())
    index = index_build(result)
    runner = graceful_execute if use_fallback else lambda g, s, p, a: execute(g, s, p, a)[0]

    print(f'{split} (fallback={use_fallback})  '
          f'{"cap":>4} {"nulls":>6} {"null%":>6} {"top8 F1":>9} {"edge1000 F1":>11}'
          f'   1-hop   2-hop   3-hop')
    summary = []
    for cap in caps:
        preds = json.loads((out / f'preds_{split}_cap{cap}.json').read_text())['rows']
        f1_top8, f1_e1000 = [], []
        per_hop = {h: [] for h in (1, 2, 3)}
        nulls = 0
        for row in rows:
            plan = preds[row['id']]['plan']
            gold = {_entity_id(a) for a in row['answers']}
            seed_id = _entity_id(_re.search(r'\[([^]]+)\]', row['question']).group(1))
            pool = index.exact_seed_candidates(seed_node_ids=[seed_id], limit=32, query_vector=[])
            if not plan:
                nulls += 1
            for budget in ('top8', 'edge1000'):
                if budget == 'top8':
                    allowed = set().union(*(c.capsule.edge_ids for c in pool[:8])) if pool else set()
                else:
                    allowed, _ = allowed_edges(pool, 'edge1000')
                pred = runner(graph, seed_id, plan, allowed)
                s = score(pred, gold)
                (f1_top8 if budget == 'top8' else f1_e1000).append(s['f1'])
                if budget == 'top8':
                    per_hop[row['hop']].append(s['f1'])
        line = dict(split=split, cap=cap, fallback=use_fallback, nulls=nulls,
                    top8_f1=float(np.mean(f1_top8)), edge1000_f1=float(np.mean(f1_e1000)),
                    per_hop_f1={str(h): float(np.mean(v)) for h, v in per_hop.items()})
        summary.append(line)
        print(f'{split} {"":<0}'
              f'{cap:>4} {nulls:>6} {100*nulls/len(rows):>6.1f} '
              f'{np.mean(f1_top8):>9.4f} {np.mean(f1_e1000):>11.4f}'
              f'   {np.mean(per_hop[1]):.3f}  {np.mean(per_hop[2]):.3f}  {np.mean(per_hop[3]):.3f}',
              flush=True)
    path = out / f'read_{split}_fallback{"1" if use_fallback else "0"}.json'
    path.write_text(json.dumps(summary, indent=1), encoding='utf8')


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--stage', choices=['preds', 'read'], required=True)
    ap.add_argument('--split', choices=['dev', 'test'], default='dev')
    ap.add_argument('--caps', default=DEFAULT_CAPS)
    ap.add_argument('--data', type=Path, default=Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa'))
    ap.add_argument('--output', type=Path, default=OUT_DEFAULT)
    ap.add_argument('--laya-cache', type=Path, default=LAYA_CACHE)
    ap.add_argument('--fallback', action='store_true',
                    help='use the GRAG-style graceful reader (route-all on null plan)')
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    caps = [int(c) for c in args.caps.split(',')]
    if args.stage == 'preds':
        stage_preds(caps, args.data, args.output, args.laya_cache, args.split)
    else:
        stage_read(caps, args.data, args.output, args.split, use_fallback=args.fallback)


if __name__ == '__main__':
    main()
