"""Capsule-size and capsule-quality study (follow-on to the capsule-generation ablation).

Answers:
  1) How much bigger can capsules get before accuracy stops improving and latency degrades?
  2) Which capsule strategies (plan-aware ranking, bigger selection budgets, anchors,
     relation diversity) raise accuracy while staying fast?

No gold answer or QA label enters construction, ranking, selection or query timing.
Annotations are used only by the post-retrieval scorer.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import gc
import hashlib
import json
import os
import pickle
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

from capsule_generation_ablation import (
    Variant, execute, index_build, samples, plans_for, sha, score,
)
from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig, _entity_id
from src.optimized_grag.graph import LocalGraph

DATA_DEFAULT = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')
PRIOR = ROOT / 'artifacts/cache/capsule_generation'

# ---------------------------------------------------------------- variants
# Name the outside-node budget deliberately: absolute node/edge budget scaled with
# a FIXED 0.30 boundary allowance (unlike the prior large/boundary30 trap, where
# 500x0.15 == 250x0.30 made two arms byte-identical).
VARIANTS = [
    Variant('size_500_1800b30', hops=3, nodes=500, edges=1800, boundary_allowance=.30),
    Variant('size_750_2700b30', hops=3, nodes=750, edges=2700, boundary_allowance=.30),
    Variant('size_1000_3600b30', hops=3, nodes=1000, edges=3600, boundary_allowance=.30),
    Variant('deep_h4_500_1800b30', hops=4, nodes=500, edges=1800, boundary_allowance=.30),
    Variant('deep_h4_750_2700b30', hops=4, nodes=750, edges=2700, boundary_allowance=.30),
    Variant('deep_h5_500_1800b30', hops=5, nodes=500, edges=1800, boundary_allowance=.30),
    Variant('big_degree_anchor', hops=3, nodes=500, edges=1800, boundary_allowance=.30,
           anchors='degree'),
    # Anchors reused verbatim from the prior study (identical config -> cache reuse).
    Variant('reference'),
    Variant('radius3_boundary30', hops=3, boundary_allowance=.30),
    Variant('deep_h5_900_3200b30', hops=5, nodes=900, edges=3200, boundary_allowance=.30),
    Variant('deep_h6_1200_4300b30', hops=6, nodes=1200, edges=4300, boundary_allowance=.30),
]
VARIANT_BY_NAME = {v.name: v for v in VARIANTS}
DEV_SCREEN = [v.name for v in VARIANTS]          # dev, seed 42
BASE_BUDGETS = ('top8', 'top16', 'edge1000', 'edge2000')
RANKS = ('index', 'plan_aware', 'rel_diverse')
BUDGET_CAP = {'edge1000': 1000, 'edge2000': 2000}
TOKEN_BUDGET = 12000
MAX_BUILD_SECONDS = 360   # bail a variant if one construction exceeds ~6 minutes
# The prior study's pinned LAYA model files (signature check reads them even on
# a plans-cache hit, so they must exist and hash-match the cached signature).
LAYA_CACHE = Path(r'C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/'
                  r't3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup')

# ---------------------------------------------------------------- helpers

def variant_signature(variant, seed, kb_sha256, source_fingerprints):
    return dict(kb_sha256=kb_sha256, variant=asdict(variant), seed=seed,
                partition_sources=source_fingerprints)


REUSE_NAMES = ('reference', 'radius3_boundary30')  # config-identical to prior study


def load_build(graph, variant, seed, out, kb_sha256, source_fingerprints):
    """Reuse prior study builds when variant config is identical; else build+cache."""
    sig = variant_signature(variant, seed, kb_sha256, source_fingerprints)
    if variant.name in REUSE_NAMES:
        prior_meta = PRIOR / f'build_{variant.name}_{seed}.json'
        prior_pkl = PRIOR / f'build_{variant.name}_{seed}.pkl'
        if prior_pkl.exists() and prior_meta.exists():
            saved = json.loads(prior_meta.read_text())
            if saved.get('cache_signature', {}).get('variant') == sig['variant'] and saved['seed'] == seed:
                meta = dict(provenance='reused capsule_generation build (loaded in place)',
                            **{k: saved.get(k) for k in ('seconds', 'capsules', 'edge_coverage',
                        'edge_memberships', 'edge_duplication', 'node_memberships', 'pickle_bytes')},
                            reused_from=str(prior_pkl))
                meta_path = out / f'build_{variant.name}_{seed}.json'
                meta_path.write_text(json.dumps(meta, indent=2), encoding='utf8')
                result = pickle.loads(prior_pkl.read_bytes())
                print(json.dumps(dict(event='build_reused', variant=variant.name, seed=seed, **{
                    k: meta.get(k) for k in ('seconds', 'capsules', 'edge_duplication')})), flush=True)
                return result, meta
    pkl = out / f'build_{variant.name}_{seed}.pkl'
    meta_path = out / f'build_{variant.name}_{seed}.json'
    if pkl.exists() and meta_path.exists():
        saved = json.loads(meta_path.read_text())
        if saved.get('cache_signature') == sig:
            result = pickle.loads(pkl.read_bytes())
            print(json.dumps(dict(event='build_cache_hit', variant=variant.name, seed=seed)),
                  flush=True)
            return result, saved
    from capsule_generation_ablation import build
    start = time.perf_counter()
    result = build(graph, variant, seed)
    elapsed = time.perf_counter() - start
    if elapsed > MAX_BUILD_SECONDS:
        raise TimeoutError(f'build {variant.name} seed {seed} took {elapsed:.0f}s > {MAX_BUILD_SECONDS}s')
    unique_edges = set().union(*(c.edge_ids for c in result.capsules))
    membership = sum(len(c.edge_ids) for c in result.capsules)
    meta = dict(variant=variant.name, seed=seed, seconds=elapsed, capsules=len(result.capsules),
        regions=len(result.regions),
        node_coverage=result.metadata['node_coverage_rate'],
        edge_coverage=len(unique_edges)/len(graph.edges),
        edge_memberships=membership,
        edge_duplication=membership/max(1, len(unique_edges)),
        node_memberships=sum(len(c.node_ids) for c in result.capsules),
        pickle_bytes=pkl.stat().st_size if pkl.exists() else None,
        cache_signature=sig, provenance='Built by capsule_size_study')
    with pkl.open('wb') as f:
        pickle.dump(result, f)
    meta['pickle_bytes'] = pkl.stat().st_size
    meta_path.write_text(json.dumps(meta, indent=2), encoding='utf8')
    print(json.dumps(dict(event='build', variant=variant.name, seed=seed, seconds=round(elapsed, 2),
                          capsules=meta['capsules'], edge_duplication=round(meta['edge_duplication'], 3),
                          pickle_mib=round(meta['pickle_bytes']/2**20, 1))), flush=True)
    return result, meta


def capsule_relation_map(result, graph):
    """Distinct relation types per capsule, keyed by capsule id (routing order
    differs from build order, so key by identity not position)."""
    return {c.id: {graph.edges[e].type for e in c.edge_ids} for c in result.capsules}


def rank_candidates(candidates, plan, mode, rel_map):
    """Runtime re-ranking of the top-32 pool. Uses only the cached LAYA plan;
    never the question's gold answer or QA labels. Ties keep index order."""
    if mode == 'index':
        return candidates
    if plan:
        wanted = {r for r, _ in plan}
    else:
        wanted = set()
    scored = []
    for i, c in enumerate(candidates):
        types = rel_map.get(c.capsule.id, set())
        s = len(wanted & types) if mode == 'plan_aware' else (len(types) if wanted else 0)
        scored.append(((-s), i, c))
    scored.sort(key=lambda t: (t[0], t[1]))
    return [c for _, _, c in scored]


def allowed_edges(ranked, mode, edge_budget=None, counts=None, header=0, token_budget=TOKEN_BUDGET):
    if mode in ('top8', 'top16'):
        n = 8 if mode == 'top8' else 16
        allowed = set().union(*(c.capsule.edge_ids for c in ranked[:n])) if ranked else set()
        return allowed, None
    if mode in BUDGET_CAP:
        allowed = set()
        for c in ranked:
            proposed = allowed | c.capsule.edge_ids
            if len(proposed) <= BUDGET_CAP[mode]:
                allowed = proposed
        return allowed, None
    if mode == 'token12000':
        allowed, used = set(), header
        for c in ranked:
            added = c.capsule.edge_ids - allowed
            extra = sum(counts[e] for e in added)
            if used + extra <= token_budget:
                allowed.update(added); used += extra
        return allowed, used
    raise ValueError(mode)


def select_mode(mode, ranked, plan, counts, header):
    """(allowed, aux) for the base selection modes; ranked already re-ranked."""
    if mode in ('top8', 'top16', 'edge1000', 'edge2000'):
        allowed, _ = allowed_edges(ranked, mode)
        return allowed, None
    allowed, used = allowed_edges(ranked, mode, counts=counts, header=header)
    return allowed, used


# ---------------------------------------------------------------- evaluation

def evaluate(graph, index, rows, predictions, variant, seed, split, out,
             budgets, ranks, counts, header, profile, rel_map):
    records = []
    for row in rows:
        match = re.search(r'\[([^]]+)\]', row['question'])
        seed_id = _entity_id(match.group(1)) if match else ''
        plan = predictions[row['id']]['plan']
        gold = {_entity_id(a) for a in row['answers']}
        start = time.perf_counter()
        ranked_pool = index.exact_seed_candidates(seed_node_ids=[seed_id], limit=32, query_vector=[])
        route_ms = (time.perf_counter() - start) * 1000
        for rank_mode in ranks:
            ranked = rank_candidates(ranked_pool, plan, rank_mode, rel_map)
            for mode in budgets:
                if mode == 'token12000' and rank_mode != 'index':
                    continue
                start = time.perf_counter()
                allowed, aux = select_mode(mode, ranked, plan, counts, header)
                predicted, visits, scanned, truncated = execute(graph, seed_id, plan, allowed)
                query_ms = route_ms + (time.perf_counter() - start) * 1000
                s = score(predicted, gold)
                rec = dict(id=row['id'], hop=row['hop'], split=split, variant=variant.name,
                           seed=seed, budget=mode, rank=rank_mode,
                           f1=s['f1'], em=s['em'], recall=s['recall'],
                           selected_edges=len(allowed),
                           context_tokens=aux,
                           query_ms=query_ms,
                           fixed_planner_ms=predictions[row['id']]['ms'],
                           abstained=plan is None, truncated=truncated)
                records.append(rec)
        # Scoring-only: annotated support on base budgets (index rank), gold used only here.
        for mode in ('top8', 'edge1000'):
            allowed, _ = allowed_edges(ranked_pool, mode)
            supported, _, _, sup_trunc = execute(graph, seed_id, row['scoring_only_plan'], allowed)
            ss = score(supported, gold)
            records.append(dict(id=row['id'], hop=row['hop'], split=split, variant=variant.name,
                               seed=seed, budget=mode, rank='index', scoring_only=True,
                               annotated_support_recall=ss['recall'],
                               annotated_complete_support=ss['complete_endpoint_coverage'],
                               support_truncated=sup_trunc))
    path = out / f'{split}_{variant.name}_{seed}_{profile}.jsonl'
    path.write_text(''.join(json.dumps(r) + '\n' for r in records), encoding='utf8')
    return records


def percentile(values, p):
    values = sorted(values)
    if not values:
        return None
    k = (len(values) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    frac = k - lo
    return values[lo] * (1 - frac) + values[hi] * frac


def aggregate_records(records, variant, seed, split):
    """Delegated to scripts/aggregate.py so the JSONL re-aggregation and the
    in-memory full-run aggregation always share one implementation. Returns
    tuple keys (budget, rank) + string keys for per-hop f1 and support."""
    import aggregate as agg_mod
    return agg_mod.aggregate_records(records, variant, seed, split)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--data', type=Path, default=DATA_DEFAULT)
    ap.add_argument('--output', type=Path, default=ROOT / 'artifacts/cache/capsule_size_study')
    ap.add_argument('--dev-screen', action='store_true',
                   help='Evaluate all DEV_SCREEN variants on dev, seed 42, budgets top8/edge1000 + plan_aware/rel_diverse ranks')
    ap.add_argument('--reaggregate', action='store_true',
                   help='Skip build/plan/evaluation; re-aggregate the JSONLs and build manifests in --output into aggregate.json + builds.json')
    ap.add_argument('--test', nargs='+', default=[],
                   help='Variants to evaluate on test, seeds 42 43 44, all budgets and ranks')
    ap.add_argument('--token12000', nargs='+', default=[],
                   help='Variants to add a token12000 budget on test seed 42')
    ap.add_argument('--history-audit', type=Path, default=ROOT / 'docs/capsule_generation_history_audit.json')
    ap.add_argument('--questions', type=int, default=100)
    ap.add_argument('--laya-cache', type=Path, default=LAYA_CACHE,
                   help='Pinned LAYA model dir; plans signature reads base/checkpoint hashes')
    args = ap.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)

    if args.reaggregate:
        import aggregate as agg_mod
        records, builds = agg_mod.run_aggregation(out, out)
        print(json.dumps(dict(event='reaggregated', records=records, builds=builds)), flush=True)
        return

    # Copy plans cache so plans_for hits (no GPU re-prediction).
    plans_src = PRIOR / 'plans.json'
    plans_dst = out / 'plans.json'
    if not plans_dst.exists():
        shutil.copy2(plans_src, plans_dst)

    audit = json.loads(args.history_audit.read_text())
    excluded = set(audit['historical_ids'])
    dev = samples(args.data, 'dev', args.questions, 61226)
    test = samples(args.data, 'test', args.questions, 6122600, excluded)

    # Protocol frozen BEFORE scoring.
    protocol = dict(
        questions_dev=[r['id'] for r in dev], questions_test=[r['id'] for r in test],
        dev_unique=len({r['id'] for r in dev}), test_unique=len({r['id'] for r in test}),
        shared_casefolded=len({r['question'].casefold() for r in dev} & {r['question'].casefold() for r in test}),
        historical_excluded_sha=hashlib.sha256(json.dumps(sorted(excluded)).encode()).hexdigest(),
        plans_sha256=sha(plans_dst),
        plans_questions_hash=json.loads(plans_dst.read_text())['signature']['questions'],
        data_fingerprints={str(p): sha(p) for p in _find_metaqa_files(args.data)},
        kb_sha256=sha(next(args.data.rglob('kb.txt'))),
        source_sha256=sha(Path(__file__)),
        variants=[asdict(v) for v in VARIANTS],
        budgets=list(BASE_BUDGETS) + ['token12000'],
        ranks=RANKS,
        token_budget=TOKEN_BUDGET,
        scope='Capsule size/quality study; latency is descriptive on a shared laptop under concurrent load',
    )
    (out / 'protocol.json').write_text(json.dumps(protocol, indent=2), encoding='utf8')
    print(json.dumps(dict(event='protocol_frozen', plans_sha=protocol['plans_sha256'][:12],
                          dev=len(dev), test=len(test), shared_casefolded=protocol['shared_casefolded'])),
          flush=True)

    args_ns = argparse.Namespace(output=out, data=args.data,
                                 base=args.laya_cache / 'base',
                                 checkpoint=args.laya_cache / 'run' / 'adapter_best.safetensors')
    predictions = plans_for(dev + test, args_ns)
    print(json.dumps(dict(event='plans_loaded', rows=len(predictions['rows']))), flush=True)

    bundle = MetaQADatasetAdapter(MetaQADatasetConfig(root=args.data)).load(limit_eval_samples=1)
    graph = LocalGraph.from_nodes_edges(bundle.graph_nodes, bundle.graph_edges)
    del bundle; gc.collect()
    print(json.dumps(dict(event='graph', nodes=len(graph.nodes), edges=len(graph.edges))), flush=True)

    counts, header = None, 0
    if args.token12000:
        fact_tokens = json.loads((ROOT / 'artifacts/cache/microsoft_graphrag/fact_tokens.json').read_text())
        edge_ids = [e.id for e in graph.edges.values()]
        # Align per-fact token counts by graph-edge order exactly as
        # scripts/score_microsoft_comparison.py does.
        counts = dict(zip(edge_ids, fact_tokens['counts']))
        assert len(counts) == len(edge_ids), 'token count alignment mismatch'
        header = fact_tokens['header_tokens']
        print(json.dumps(dict(event='token_budgets', header=header, facts=len(counts))), flush=True)

    source_fingerprints = {str(p.relative_to(ROOT)): sha(p) for p in sorted((ROOT / 'src/optimized_grag/partitioning').glob('*.py'))}
    kb_sha = protocol['kb_sha256']

    all_aggregates = []
    build_metas = {}

    # ---- DEV screen: seed 42, all variants, base budgets + plan_aware + rel_diverse
    if args.dev_screen:
        for name in DEV_SCREEN:
            variant = VARIANT_BY_NAME[name]
            result, meta = load_build(graph, variant, 42, out, kb_sha, source_fingerprints)
            build_metas[(name, 42)] = meta
            index = index_build(result)
            rel_map = capsule_relation_map(result, graph)
            records = evaluate(graph, index, dev, predictions['rows'], variant, 42, 'dev',
                               out, BASE_BUDGETS, ('index', 'plan_aware', 'rel_diverse'),
                               counts, header, 'screen', rel_map)
            agg = aggregate_records(records, name, 42, 'dev')
            agg['variant'], agg['split'], agg['seed'] = name, 'dev', 42
            all_aggregates.append(agg)
            print(json.dumps(dict(event='dev_screen', variant=name,
                                  top8_f1=round(agg.get(('top8', 'index'), {}).get('f1', 0), 4),
                                  edge1000_f1=round(agg.get(('edge1000', 'index'), {}).get('f1', 0), 4),
                                  build_s=round(meta.get('seconds', 0), 1))), flush=True)
            del index, result; gc.collect()

    # ---- TEST: seeds 42 43 44, promoted variants, all budgets + ranks
    if args.test:
        for name in args.test:
            variant = VARIANT_BY_NAME[name]
            for seed in (42, 43, 44):
                result, meta = load_build(graph, variant, seed, out, kb_sha, source_fingerprints)
                build_metas[(name, seed)] = meta
                index = index_build(result)
                rel_map = capsule_relation_map(result, graph)
                records = evaluate(graph, index, test, predictions['rows'], variant, seed, 'test',
                                   out, BASE_BUDGETS, ('index', 'plan_aware', 'rel_diverse'),
                                   counts, header, 'test', rel_map)
                agg = aggregate_records(records, name, seed, 'test')
                agg['variant'], agg['split'], agg['seed'] = name, 'test', seed
                all_aggregates.append(agg)
                if name in args.token12000 and seed == 42:
                    recs12k = evaluate(graph, index, test, predictions['rows'], variant, seed, 'test',
                                        out, ('token12000',), ('index',),
                                        counts, header, 'token12000', rel_map)
                    agg12k = aggregate_records(recs12k, name, seed, 'test')
                    agg12k['variant'], agg12k['split'], agg12k['seed'] = name, 'test', seed
                    all_aggregates.append(agg12k)
                    print(json.dumps(dict(event='token12000', variant=name,
                                          f1=round(agg12k.get(('token12000', 'index'), {}).get('f1', 0), 4),
                                          tokens_mean=round(agg12k.get(('token12000', 'index'), {}).get('context_tokens_mean', 0), 1))),
                          flush=True)
                print(json.dumps(dict(event='test', variant=name, seed=seed,
                                      top8_f1=round(agg.get(('top8', 'index'), {}).get('f1', 0), 4))),
                      flush=True)
                del index, result; gc.collect()

    # ---- Write aggregate.json: one record per variant x split x seed x budget x rank,
    # with nested "scalars" / "hop_f1" / "support" so distinct per-combo metric
    # sets never collide on shared scalar names. Same shape as --reaggregate.
    import aggregate as agg_mod
    final_records = []
    for agg in all_aggregates:
        variant, split, seed = agg['variant'], agg['split'], agg['seed']
        final_records.extend(agg_mod.build_records(agg, variant, split, seed))
    build_meta_flat = []
    for (name, seed), meta in sorted(build_metas.items()):
        entry = dict(name=name, seed=seed)
        for k in agg_mod._BUILD_FIELDS:
            entry[k] = meta.get(k)
        build_meta_flat.append(entry)
    (out / 'aggregate.json').write_text(json.dumps(final_records, indent=2), encoding='utf8')
    (out / 'builds.json').write_text(json.dumps(build_meta_flat, indent=2), encoding='utf8')
    print(json.dumps(dict(event='complete', records=len(final_records),
                          builds=len(build_metas))), flush=True)


def _find_metaqa_files(data):
    from src.adapters.datasets.metaqa import _find_metaqa_file
    return [_find_metaqa_file(data, f'{h}-hop', 'vanilla', f'qa_{s}.txt') for h in (1, 2, 3) for s in ('dev', 'test')] \
         + [_find_metaqa_file(data, f'{h}-hop', f'qa_{s}_qtype.txt') for h in (1, 2, 3) for s in ('dev', 'test')]


if __name__ == '__main__':
    main()
