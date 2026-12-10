"""Deep campaign: push accuracy further, latency allowed to grow.

Predeclared design (frozen before any evaluation):
  Delivery arms (cached builds, seed 42):
    radius3_boundary30, louvin_radius3 -> artifacts/cache/capsule_generation/
    deep_h4_750_2700b30, size_1000_3600b30 -> artifacts/cache/capsule_size_study/
  Token budgets: 12000 (existing MS-comparison condition) and 24000 (new, declared
    here; ~2x delivered facts, retrieval still single-digit ms p50).
  Reader modes (annotation-free: LAYA cap-24 plan + delivered facts only):
    plain     - frozen execute() (null plan -> empty set; the legacy cliff)
    graceful  - null plan -> 1-step route-all over delivered seed relations
    repair    - plain, plus dead-end repair: when a plan step finds no delivered
                 fact, try EVERY delivered relation at the frontier for that step
                 (beam over distinct (rel,dir)); remaining plan suffix continues
                 from the union. Rescues 2/3-hop questions whose intermediate
                 facts the budget dropped.
  Plans: cap-24 (dev-selected pool width; test predictions already locked-read).
Stage `dev` ranks all 24 combos (4 arms x 2 budgets x 3 readers) by dev top8 F1;
stage `test` does the single locked test read of the top-2 combos.
"""
from __future__ import annotations
import argparse
import gc
import json
import pickle
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

from capsule_generation_ablation import LocalGraph, index_build, execute, score
from capsule_pool_width_experiment import graceful_execute, split_rows, delivered_relations
from score_microsoft_comparison import pack_capsules, presence
from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig, _entity_id

PRIOR = ROOT / 'artifacts/cache/capsule_generation'
SIZE = ROOT / 'artifacts/cache/capsule_size_study'
PW = ROOT / 'artifacts/cache/capsule_pool_width'
OUT = ROOT / 'artifacts/cache/capsule_deep_campaign'

ARMS = {
    'radius3_boundary30': PRIOR / 'build_radius3_boundary30_42.pkl',
    'louvain_radius3': PRIOR / 'build_louvain_radius3_42.pkl',
    'deep_h4_750_2700b30': SIZE / 'build_deep_h4_750_2700b30_42.pkl',
    'size_1000_3600b30': SIZE / 'build_size_1000_3600b30_42.pkl',
}
BUDGETS = (12000, 24000)
READERS = ('plain', 'graceful', 'repair')


def repair_execute(graph, seed, plan, allowed, max_visits=5000):
    """execute() + dead-end repair on undelivered plan steps."""
    if not plan:
        return set()
    out_adj, in_adj = defaultdict(list), defaultdict(list)
    for eid in allowed:
        e = graph.edges[eid]
        out_adj[e.source_id].append((e.type, 'out', e.target_id, eid))
        in_adj[e.target_id].append((e.type, 'in', e.source_id, eid))
    frontier = {seed: [()]}
    visited = 0
    for rel, dirn in plan:
        adj = out_adj if dirn == 'out' else in_adj
        after = {}
        steps = [(rel.upper(), dirn)]
        dead = True
        for node, witnesses in sorted(frontier.items()):
            for used in witnesses:
                for r, d, tgt, eid in adj.get(node, ()):
                    if (r, d) not in steps or eid in used:
                        continue
                    dead = False
                    break
        if dead:
            # Repair step: every delivered (rel,dir) at the frontier.
            options = set()
            for node in frontier:
                for r, d, _t, _e in out_adj.get(node, ()):
                    options.add((r, d))
                for r, d, _t, _e in in_adj.get(node, ()):
                    options.add((r, d))
            steps = sorted(options)
        after = {}
        for node, witnesses in sorted(frontier.items()):
            for used in witnesses:
                for r, d, tgt, eid in adj.get(node, ()):
                    if (r, d) not in steps or eid in used:
                        continue
                    visited += 1
                    if visited > max_visits:
                        return set()
                    bucket = after.setdefault(tgt, [])
                    if len(bucket) < 2 and all(w[-1] != eid for w in bucket):
                        bucket.append((*used, eid))
        frontier = after
        if not frontier:
            return set()
    return set(frontier) - {seed}


def reader(mode):
    if mode == 'plain':
        return lambda g, s, p, a: execute(g, s, p, a)[0]
    if mode == 'graceful':
        return lambda g, s, p, a: graceful_execute(g, s, p, a)
    if mode == 'repair':
        return lambda g, s, p, a: (repair_execute(g, s, p, a) if p else graceful_execute(g, s, p, a))
    raise ValueError(mode)


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--stage', choices=['dev', 'test'], required=True)
    ap.add_argument('--data', type=Path, default=Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa'))
    ap.add_argument('--combos', default='',
                    help='test stage: arm:budget:reader list (default: top-2 from dev ranking)')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    bundle = MetaQADatasetAdapter(MetaQADatasetConfig(root=args.data)).load(limit_eval_samples=1)
    graph = LocalGraph.from_nodes_edges(nodes=bundle.graph_nodes, edges=bundle.graph_edges)
    counts = dict(zip([e.id for e in bundle.graph_edges],
                      json.loads((ROOT / 'artifacts/cache/microsoft_graphrag/fact_tokens.json')
                                 .read_text())['counts']))
    header = json.loads((ROOT / 'artifacts/cache/microsoft_graphrag/fact_tokens.json').read_text())['header_tokens']
    del bundle
    gc.collect()

    split = args.stage
    rows = split_rows(args.data, split)
    plans = json.loads((PW / f'preds_{split}_cap24.json').read_text())['rows']

    if split == 'dev':
        combos = [(a, b, r) for a in ARMS for b in BUDGETS for r in READERS]
    elif args.combos:
        combos = [tuple(c.split(':')) for c in args.combos.split(',')]
    else:
        ranked = json.loads((OUT / 'ranking_dev.json').read_text())[:2]
        combos = [(r['arm'], r['budget'], r['reader']) for r in ranked]
    print(json.dumps(dict(event='campaign_start', stage=split,
                          combos=[list(c) for c in combos])), flush=True)

    indices = {}
    for arm in {c[0] for c in combos}:
        result = pickle.loads(ARMS[arm].read_bytes())
        idx = index_build(result)
        indices[arm] = idx
        print(json.dumps(dict(event='index', arm=arm, capsules=len(result.capsules))), flush=True)

    records = []
    for arm, budget, rmode in combos:
        run = reader(rmode)
        f1s, ems = defaultdict(list), defaultdict(list)
        lat = []
        for row in rows:
            qid = row['id']
            plan = plans[qid]['plan']
            gold = {_entity_id(a) for a in row['answers']}
            seed = _entity_id(re.search(r'\[([^]]+)\]', row['question']).group(1))
            t0 = time.perf_counter()
            pool = indices[arm].exact_seed_candidates(seed_node_ids=[seed], limit=32, query_vector=[])
            allowed, tokens = pack_capsules(pool, counts, budget, header)
            t1 = time.perf_counter()
            predicted = run(graph, seed, plan, allowed)
            t2 = time.perf_counter()
            s = score(predicted, gold)
            f1s[row['hop']].append(s['f1']); f1s[0].append(s['f1'])
            ems[row['hop']].append(s['em']); ems[0].append(s['em'])
            lat.append((t2 - t0) * 1000)
        rec = dict(arm=arm, budget=budget, reader=rmode,
                   f1=float(np.mean(f1s[0])),
                   f1_per_hop={str(h): float(np.mean(v)) for h, v in sorted(f1s.items()) if h},
                   em=float(np.mean(ems[0])),
                   p50_ms=float(np.percentile(lat, 50)),
                   p95_ms=float(np.percentile(lat, 95)))
        records.append(rec)
        print(json.dumps(dict(event='combo', stage=split,
                              **{k: rec[k] for k in ('arm', 'budget', 'reader', 'f1', 'em',
                                                     'p50_ms', 'p95_ms', 'f1_per_hop')})), flush=True)

    if split == 'dev':
        ranked = sorted(records, key=lambda r: -r['f1'])
        (OUT / 'ranking_dev.json').write_text(json.dumps(ranked, indent=1), encoding='utf8')
        print(json.dumps(dict(event='ranking', top=[(r['arm'], r['budget'], r['reader'], r['f1'])
                                            for r in ranked[:6]])), flush=True)
    else:
        (OUT / f'test_results_{time.strftime("%Y%m%d")}.json').write_text(
            json.dumps(records, indent=1), encoding='utf8')
        print(json.dumps(dict(event='test_done', combos=[(r['arm'], r['budget'], r['reader'])
                                                    for r in records])), flush=True)


if __name__ == '__main__':
    main()
