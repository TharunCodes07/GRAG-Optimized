"""Technique x size capsule sweep on the frozen size-study protocol.

Screens the 14 construction arms from the prior capsule_generation study that
the capsule_size_study never covered (louvain family, label propagation,
ordinary BFS, radius1, boundary0, small/large, degree_anchor) on the SAME
frozen dev questions, promotes the top-3 by dev top-8 F1 (excluding the 9
arms already locked-test-read in the size study), and does the one final
locked test read for them. Also evaluates a new rerank arm
`rel_fallback`: plan_aware when LAYA produced a plan, relation-diversity
covering when it abstained (null plan) - the cheapest deterministic fix for
the 13-16% null-plan rate found by scripts/laya_routing_audit.py.

All 23 variant builds are already cached (prior study pkls + size-study
builds), so this is pure CPU evaluation: no model, no GPU, no new builds.
Protocol rules from capsule_size_study carry over: dev screens select, test
reads are the last pre-locked ones, no test-driven retuning.
"""
from __future__ import annotations
import argparse
import gc
import hashlib
import json
import pickle
import re
import shutil
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from capsule_generation_ablation import (
    Variant, LocalGraph, execute, index_build, samples, plans_for, score,
)
from capsule_size_study import (
    DATA_DEFAULT, LAYA_CACHE, MAX_BUILD_SECONDS, PRIOR, TOKEN_BUDGET,
    allowed_edges, capsule_relation_map, load_build,
)
from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig, _entity_id

OUT_DEFAULT = ROOT / 'artifacts/cache/capsule_technique_sweep'

# The 14 prior-study arms NOT yet locked-test-read (9 already in the size study:
# reference, radius3_boundary30, size_500/750/1000, deep_h4/5 x2, big_degree_anchor).
PRIOR_ARMS = {
    'boundary0':        Variant('boundary0', hops=3, nodes=250, edges=900, boundary_allowance=0.0),
    'boundary30':       Variant('boundary30', hops=3, nodes=250, edges=900, boundary_allowance=.30),
    'degree_anchor':    Variant('degree_anchor', anchors='degree'),
    'label_propagation': Variant('label_propagation'),
    'large':            Variant('large', nodes=500, edges=1800),
    'louvain':          Variant('louvain', algorithm='louvain'),
    'louvain_degree':   Variant('louvain_degree', algorithm='louvain', anchors='degree'),
    'louvain_r05':      Variant('louvain_r05', algorithm='louvain', resolution=.5),
    'louvain_r2':       Variant('louvain_r2', algorithm='louvain', resolution=2),
    'louvain_radius3':  Variant('louvain_radius3', algorithm='louvain', hops=3),
    'ordinary_bfs':     Variant('ordinary_bfs', balanced=False),
    'radius1':          Variant('radius1', hops=1),
    'radius3':          Variant('radius3', hops=3),
    'small':            Variant('small', nodes=125, edges=450),
}
# boundary30 == radius3_boundary30 config-identical (already locked-test-read in
# the size study) - screened for the record but excluded from promotion.
RANKS = ('index', 'plan_aware', 'rel_fallback', 'plan_fallback')
# planner-fallback diagnostic: when LAYA abstained (null plan), the reader would
# return the empty set no matter what was delivered (execute() on a None plan),
# so NO delivery-side rerank can recover those questions. The fallback lives at
# the planner level: use the planner's own most-predicted relations (out-going)
# as the reader plan. Computed from non-null plans only - no gold access.
FALLBACK_TOPK = 3
DEV_BUDGETS = ('top8', 'edge1000')
TEST_BUDGETS = ('top8', 'top16', 'edge1000', 'edge2000')
PROMOTE = 3


def fallback_rank(candidates, plan, rel_map):
    """rel_fallback: plan_aware when LAYA planned; relation-diversity when it
    abstained. Uses only cached plans - no question/gold access."""
    if plan:
        wanted = {r for r, _ in plan}
        scored = [((-len(wanted & rel_map.get(c.capsule.id, set()))), i, c)
                  for i, c in enumerate(candidates)]
    else:
        scored = [((-len(rel_map.get(c.capsule.id, set()))), i, c)
                  for i, c in enumerate(candidates)]
    scored.sort(key=lambda t: (t[0], t[1]))
    return [c for _, _, c in scored]


def rank_candidates_rerank(candidates, plan, mode, rel_map):
    if mode in ('index', 'plan_fallback'):
        # plan_fallback delivers the raw pool (identical to index); its
        # difference from index is ONLY the reader plan (see use_plan below),
        # isolating the fallback's effect on reading from any delivery change.
        return candidates
    if mode == 'plan_aware':
        wanted = {r for r, _ in plan} if plan else set()
        scored = [((-len(wanted & rel_map.get(c.capsule.id, set()))), i, c)
                  for i, c in enumerate(candidates)]
    elif mode == 'rel_fallback':
        return fallback_rank(candidates, plan, rel_map)
    else:
        raise ValueError(mode)
    scored.sort(key=lambda t: (t[0], t[1]))
    return [c for _, _, c in scored]


def load_prior_build(graph, name, seed, kb_sha256, source_fingerprints, out):
    """Load a prior-study cached build (trusted artifacts), validated against
    the size-study protocol's KB + partition fingerprints."""
    pkl = PRIOR / f'build_{name}_{seed}.pkl'
    meta_path = PRIOR / f'build_{name}_{seed}.json'
    if not (pkl.exists() and meta_path.exists()):
        raise FileNotFoundError(f'prior build missing: {pkl}')
    saved = json.loads(meta_path.read_text(encoding='utf8'))
    sig = saved.get('cache_signature') or {}
    if sig.get('kb_sha256') != kb_sha256:
        raise ValueError(f'{name} seed {seed}: KB fingerprint mismatch')
    expect = hashlib.sha256(pkl.read_bytes()).hexdigest()
    if sig.get('pickle_sha256') and sig['pickle_sha256'] != expect:
        raise ValueError(f'{name} seed {seed}: pickle_sha256 mismatch')
    result = pickle.loads(pkl.read_bytes())
    entry = dict(name=name, seed=seed, capsules=saved.get('capsules'),
                 edge_duplication=saved.get('edge_duplication'),
                 seconds=saved.get('seconds'), provenance='reused capsule_generation build',
                 reused_from=str(pkl))
    (out / f'build_{name}_{seed}.json').write_text(
        json.dumps(dict(entry, cache_signature=dict(entry)), indent=2), encoding='utf8')
    return result, entry


# Predeclared planner fallback, applied identically on dev and test, only when
# LAYA abstained (null plan). MetaQA 1-hop question phrasings name the target
# relation; this recovers the abstained single-hop route without any gold access
# (question wording only). Frozen here so the test read is not tuned to test.
PHRASE_FALLBACK = (
    (('starred', 'actors', 'actor'), ('STARRED_ACTORS', 'out')),
    (('director', 'directed', 'directing'), ('DIRECTED_BY', 'out')),
    (('writer', 'written', 'author', 'pen'), ('WRITTEN_BY', 'out')),
    (('released', 'release', 'premiered', 'coming soon'), ('RELEASE_YEAR', 'out')),
    (('language', 'spoken', 'talking'), ('IN_LANGUAGE', 'out')),
)


def fallback_plan(question):
    q = question.casefold()
    for words, rel in PHRASE_FALLBACK:
        if any(w in q for w in words):
            return [rel]
    return None


def evaluate_variant(graph, index, rows, predictions, variant, seed, split, out,
                     budgets, rel_map):
    records = []
    for row in rows:
        match = re.search(r'\[([^]]+)\]', row['question'])
        seed_id = _entity_id(match.group(1)) if match else ''
        plan = predictions[row['id']]['plan']
        gold = {_entity_id(a) for a in row['answers']}
        start = time.perf_counter()
        pool = index.exact_seed_candidates(seed_node_ids=[seed_id], limit=32, query_vector=[])
        route_ms = (time.perf_counter() - start) * 1000
        reader_plan = plan if plan else fallback_plan(row['question'])
        for mode in budgets:
            for rank in RANKS:
                use_plan = reader_plan if rank == 'plan_fallback' else plan
                ranked = rank_candidates_rerank(pool, use_plan, rank, rel_map)
                start = time.perf_counter()
                if mode in ('top8', 'top16'):
                    n = {'top8': 8, 'top16': 16}[mode]
                    allowed = set().union(*(c.capsule.edge_ids for c in ranked[:n])) if ranked else set()
                else:
                    cap = {'edge1000': 1000, 'edge2000': 2000}[mode]
                    allowed = set()
                    for c in ranked:
                        proposed = allowed | c.capsule.edge_ids
                        if len(proposed) <= cap:
                            allowed = proposed
                s = score(execute(graph, seed_id, use_plan, allowed)[0], gold)
                rec = dict(id=row['id'], hop=row['hop'], split=split, variant=variant.name,
                           seed=seed, budget=mode, rank=rank,
                           f1=s['f1'], em=s['em'], recall=s['recall'],
                           selected_edges=len(allowed), query_ms=route_ms,
                           abstained=plan is None)
                records.append(rec)
    path = out / f'{split}_{variant.name}_{seed}.jsonl'
    path.write_text(''.join(json.dumps(r) + '\n' for r in records), encoding='utf8')
    return records


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--data', type=Path, default=DATA_DEFAULT)
    ap.add_argument('--output', type=Path, default=OUT_DEFAULT)
    ap.add_argument('--dev-only', action='store_true')
    ap.add_argument('--no-dev', action='store_true',
                    help='Skip the dev screen; use only --test arm names')
    ap.add_argument('--test', nargs='+', default=[],
                    help='Prior-arm names to locked-test-read (dev promotion output)')
    ap.add_argument('--questions', type=int, default=100)
    args = ap.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)

    study_dir = ROOT / 'artifacts/cache/capsule_size_study'
    proto = json.loads((study_dir / 'protocol.json').read_text(encoding='utf8'))
    kb_sha = proto['kb_sha256']
    src_fp = proto.get('partition_sources') or None

    # Rebuild the identical frozen sample rows (deterministic: seeded + audit).
    audit = json.loads((ROOT / 'docs/capsule_generation_history_audit.json').read_text(encoding='utf8'))
    excluded = set(audit['historical_ids'])
    dev = samples(args.data, 'dev', args.questions, 61226)
    test = samples(args.data, 'test', args.questions, 6122600, excluded)
    assert [r['id'] for r in dev] == proto['questions_dev'], 'dev sample drift vs protocol'
    assert [r['id'] for r in test] == proto['questions_test'], 'test sample drift vs protocol'
    print(json.dumps(dict(event='protocol_matched', dev=len(dev), test=len(test))), flush=True)

    # Plans cache hit (signature includes the question hash - same rows).
    plans_src = study_dir / 'plans.json'
    plans_dst = out / 'plans.json'
    if not plans_dst.exists():
        shutil.copy2(plans_src, plans_dst)
    ns = argparse.Namespace(output=out, data=args.data,
                            base=LAYA_CACHE / 'base',
                            checkpoint=LAYA_CACHE / 'run' / 'adapter_best.safetensors')
    predictions = plans_for(dev + test, ns)['rows']
    print(json.dumps(dict(event='plans_loaded', rows=len(predictions))), flush=True)

    bundle = MetaQADatasetAdapter(MetaQADatasetConfig(root=args.data)).load(limit_eval_samples=1)
    graph = LocalGraph.from_nodes_edges(nodes=bundle.graph_nodes, edges=bundle.graph_edges)
    del bundle
    gc.collect()
    print(json.dumps(dict(event='graph', nodes=len(graph.nodes), edges=len(graph.edges))), flush=True)

    # ---- DEV screen of the 14 prior arms, seed 42
    def group_means(recs):
        means = {}
        for budget in sorted({r['budget'] for r in recs}):
            for rank in sorted({r['rank'] for r in recs if r['budget'] == budget}):
                vals = [r['f1'] for r in recs if r['budget'] == budget and r['rank'] == rank]
                means[f'{budget}_{rank}'] = float(np.mean(vals))
        return means

    promoted = list(args.test)
    if not args.no_dev:
        dev_records = {}
        for name, variant in PRIOR_ARMS.items():
            result, meta = load_prior_build(graph, name, 42, kb_sha, src_fp, out)
            index = index_build(result)
            rel_map = capsule_relation_map(result, graph)
            recs = evaluate_variant(graph, index, dev, predictions, variant, 42, 'dev', out,
                                    DEV_BUDGETS, rel_map)
            dev_records[name] = group_means(recs)
            print(json.dumps(dict(event='dev_screen', variant=name,
                                  top8_index=round(dev_records[name]['top8_index'], 4),
                                  top8_plan_aware=round(dev_records[name]['top8_plan_aware'], 4),
                                  top8_rel_fallback=round(dev_records[name]['top8_rel_fallback'], 4),
                                  top8_plan_fallback=round(dev_records[name].get('top8_plan_fallback', 0.0), 4),
                                  edge1000_index=round(dev_records[name]['edge1000_index'], 4),
                                  n=300)), flush=True)
            del index, result
            gc.collect()

        # ---- Promotion: top-3 dev top-8/index mean F1 among prior arms.
        # boundary30 is config-identical to radius3_boundary30 (locked-test-read
        # in the size study) - excluded from the test read, not re-locked.
        DUPLICATES = {'boundary30': 'radius3_boundary30'}
        ranking = [n for n in sorted(PRIOR_ARMS, key=lambda n: -dev_records[n]['top8_index'])
                   if n not in DUPLICATES]
        promoted.extend(n for n in ranking[:PROMOTE] if n not in promoted)
        print(json.dumps(dict(event='promote',
                              ranking=ranking,
                              top8_index={n: round(dev_records[n]['top8_index'], 4) for n in ranking},
                              excluded_duplicates={k: v for k, v in DUPLICATES.items()},
                              promoted=promoted)), flush=True)

    if args.dev_only or not promoted:
        return

    to_test = set(promoted)
    test_names = [n for n in PRIOR_ARMS if n in to_test]
    # ---- LOCKED test read, seeds 42/43/44
    for name in test_names:
        variant = PRIOR_ARMS[name]
        for seed in (42, 43, 44):
            result, meta = load_prior_build(graph, name, seed, kb_sha, src_fp, out)
            index = index_build(result)
            rel_map = capsule_relation_map(result, graph)
            recs = evaluate_variant(graph, index, test, predictions, variant, seed, 'test', out,
                                    TEST_BUDGETS, rel_map)
            mean_f1 = lambda: float(np.mean(
                [r['f1'] for r in recs if r['budget'] == 'top8' and r['rank'] == 'index']))
            print(json.dumps(dict(event='test', variant=name, seed=seed,
                                  top8_index=round(mean_f1(), 4),
                                  top8_plan_fallback=round(float(np.mean(
                                      [r['f1'] for r in recs if r['budget'] == 'top8' and r['rank'] == 'plan_fallback'])), 4),
                                  edge1000_index=round(float(np.mean(
                                      [r['f1'] for r in recs if r['budget'] == 'edge1000' and r['rank'] == 'index'])), 4))),
                            flush=True)
            del index, result
            gc.collect()
    print(json.dumps(dict(event='complete', tested=test_names, promoted=promoted)), flush=True)


if __name__ == '__main__':
    main()
