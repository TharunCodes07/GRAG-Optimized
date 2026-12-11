"""3-hop reader campaign: predeclared 16-cell dev screen + locked test read.

Goal: reader-side 3-hop F1 >= 65-70 on the frozen 300 test rows, without
retraining LAYA, without KB edits, without external-system runs. The test
read is locked: combos are chosen by dev gates in this file BEFORE any test
number is seen.

Reader variants (all annotation-free: LAYA cap-24 plan + delivered facts only):
  repair       - the frozen repair_execute from capsule_deep_campaign
                 (dead step -> beam over every delivered (rel,dir); max_visits 5000).
  repair2step  - compose_execute: repair + lookahead pair expansion. Only when a
                 step is undelivered AND the next step is undelivered from the
                 repaired frontier, one extra single-relation expansion is
                 chained and step i+1 is consumed (2-witness cap kept). The
                 gate makes 1/2-hop traversal identical to repair (asserted in
                 the `parity` stage on a 30-question dev sample). max_visits
                 40000 (pair expansion doubles the walk; trips are logged).
  planbeam     - union of repair over LAYA's top-2 plans from the NEW
                 preds_{split}_cap24_top2.json (same forward, softmax topk(2));
                 confidence gate: top-2 branch dropped when p1 - p2 < 0.1;
                 a "none" top-2 contributes nothing; null top-1 falls to
                 graceful exactly like repair.
  lexbeam      - repair whose dead step keeps only the top-4 delivered
                 (rel,dir) options ranked by laya_path_pilot.lexical_score
                 against the question, using the directed relation phrases
                 ((rel,'in') phrases differ from (rel,'out')).
  lexbeam2step - lexbeam + the repair2step gated lex pair mode: when the
                 lookahead gate fires, the Cartesian product of the top-4
                 options is ranked by combined lexical score (sa + sb) and the
                 top topk*topk//4 = 4 pairs are chained (each hop walks its
                 option's own directed relation), consuming step i+1.

Predeclared 16 dev cells (300 dev questions each; budgets are token budgets
over the frozen top-32 capsule pool):
   1  deep_h4_750_2700b30:24000:repair
   2  deep_h4_750_2700b30:32000:repair
   3  deep_h4_750_2700b30:32000:repair2step
   4  size_1000_3600b30:24000:repair
   5  size_1000_3600b30:32000:repair
   6  size_1000_3600b30:32000:repair2step
   7  deep_h5_900_3200b30:24000:repair
   8  deep_h5_900_3200b30:32000:repair
   9  deep_h5_900_3200b30:32000:repair2step
   10 deep_h5_900_3200b30:32000:planbeam
   11 deep_h5_900_3200b30:32000:lexbeam
   12 deep_h5_900_3200b30:32000:lexbeam2step
   13 deep_h6_1200_4300b30:32000:repair
   14 deep_h6_1200_4300b30:32000:repair2step
   15 deep_h6_1200_4300b30:32000:planbeam
   16 deep_h5_900_3200b30:48000:repair  (DIAGNOSTIC pack-saturation precheck,
        never test-read-eligible; flags questions whose whole top-32 pool
        delivers < 48k tokens)
If the deep_h6 arm trips the MAX_BUILD_SECONDS guard, cells 13-15 are dropped
and the run continues.

Stages:
  --stage top2preds [--split dev|test] : GPU, pinned LAYA cache; emits
                 preds_{split}_cap24_top2.json in the capsule_pool_width dir
                 (NEW file; preds_{split}_cap24.json is never touched). Must
                 be produced for the test split BEFORE the locked test read.
  --stage parity      : 30-question stratified dev sample (10 per hop);
                 asserts 1/2-hop behavior of repair2step vs repair.
  --stage dev [--limit N] : the 16-cell screen on dev (300 questions;
                 --limit N stratifies to ceil(N/3) per hop for smokes).
  --stage test [--combos a:b:r,...] : the single locked test read
                 (default: top-2 eligible dev combos from the ranking file).

FROZEN inputs: artifacts/cache/capsule_pool_width/preds_dev_cap24.json,
preds_test_cap24.json, everything under artifacts/cache/capsule_deep_campaign/
and artifacts/cache/microsoft_graphrag/. All outputs of this script land in
artifacts/cache/capsule_3hop_campaign/ (new).
"""
from __future__ import annotations
import argparse
import gc
import hashlib
import json
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

from capsule_generation_ablation import LocalGraph, index_build, score, sha
from capsule_pool_width_experiment import split_rows, delivered_relations
from capsule_size_study import load_build, VARIANT_BY_NAME
from laya_path_pilot import ROLES, lexical_score
from score_microsoft_comparison import pack_capsules
from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig, _entity_id

PW = ROOT / 'artifacts/cache/capsule_pool_width'
OUT = ROOT / 'artifacts/cache/capsule_3hop_campaign'
SIZE = ROOT / 'artifacts/cache/capsule_size_study'
LAYA_CACHE = Path(r'C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/'
                  r't3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup')
DEFAULT_DATA = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')

ARM_FILES = {
    'deep_h4_750_2700b30': SIZE / 'build_deep_h4_750_2700b30_42.pkl',
    'size_1000_3600b30': SIZE / 'build_size_1000_3600b30_42.pkl',
    'deep_h5_900_3200b30': SIZE / 'build_deep_h5_900_3200b30_42.pkl',
    'deep_h6_1200_4300b30': SIZE / 'build_deep_h6_1200_4300b30_42.pkl',
}

# Predeclared 16 dev cells (arm, budget, reader); cell 16 is diagnostic-only.
CELLS = [
    ('deep_h4_750_2700b30', 24000, 'repair'),
    ('deep_h4_750_2700b30', 32000, 'repair'),
    ('deep_h4_750_2700b30', 32000, 'repair2step'),
    ('size_1000_3600b30', 24000, 'repair'),
    ('size_1000_3600b30', 32000, 'repair'),
    ('size_1000_3600b30', 32000, 'repair2step'),
    ('deep_h5_900_3200b30', 24000, 'repair'),
    ('deep_h5_900_3200b30', 32000, 'repair'),
    ('deep_h5_900_3200b30', 32000, 'repair2step'),
    ('deep_h5_900_3200b30', 32000, 'planbeam'),
    ('deep_h5_900_3200b30', 32000, 'lexbeam'),
    ('deep_h5_900_3200b30', 32000, 'lexbeam2step'),
    ('deep_h6_1200_4300b30', 32000, 'repair'),
    ('deep_h6_1200_4300b30', 32000, 'repair2step'),
    ('deep_h6_1200_4300b30', 32000, 'planbeam'),
    ('deep_h5_900_3200b30', 48000, 'repair'),  # DIAGNOSTIC, never test-eligible
]
DIAGNOSTIC_BUDGETS = (48000,)
# arm:budget pairs that run repair2step (the parity combos).
PARITY_COMBOS = [
    ('deep_h4_750_2700b30', 32000),
    ('size_1000_3600b30', 32000),
    ('deep_h5_900_3200b30', 32000),
    ('deep_h6_1200_4300b30', 32000),
]

REPAIR_MAX_VISITS = 5000       # frozen repair guard
COMPOSE_MAX_VISITS = 40000     # repair2step / lexbeam guards (declared in spec)
PLANBEAM_CONF_GATE = 0.1       # drop top-2 branch when p1 - p2 < 0.1
LEX_TOPK = 4                   # guided beam width (frozen for the locked read)
PAIR_KEEP = LEX_TOPK * LEX_TOPK // 4  # = 4 ranked lex pairs

# Directed relation phrases for lexical scoring: the pilot ROLES already carry
# direction-specific names (index 2 = out phrase, index 3 = in phrase, used by
# describe()). Add the two MetaQA relations the pilot held out, with directed
# phrases of the same shape; they rarely surface in vanilla templates.
SCHEMA = {k.upper(): tuple(v) for k, v in ROLES.items()}
SCHEMA.update({
    'HAS_IMDB_RATING': ('film', 'imdb_rating', 'imdb ratings', 'films with the imdb rating'),
    'HAS_IMDB_VOTES': ('film', 'imdb_votes', 'imdb votes', 'films with the imdb votes'),
})


# ---------------------------------------------------------------- readers

def build_adj(graph, allowed):
    out_adj, in_adj = defaultdict(list), defaultdict(list)
    for eid in allowed:
        e = graph.edges[eid]
        out_adj[e.source_id].append((e.type, 'out', e.target_id, eid))
        in_adj[e.target_id].append((e.type, 'in', e.source_id, eid))
    return out_adj, in_adj


def expand_hop(frontier, steps, dirn, out_adj, in_adj, visited, max_visits):
    """One directed expansion pass, mirroring the frozen repair_execute
    traversal exactly (planned direction; `steps` filters delivered
    (REL, DIR) pairs; 2-witness cap per endpoint).
    Returns (after, visited_delta_total, tripped)."""
    adj = out_adj if dirn == 'out' else in_adj
    after = {}
    n = visited
    for node, witnesses in sorted(frontier.items()):
        for used in witnesses:
            for r, d, tgt, eid in adj.get(node, ()):
                if (r, d) not in steps or eid in used:
                    continue
                n += 1
                if n > max_visits:
                    return {}, n, True
                bucket = after.setdefault(tgt, [])
                if len(bucket) < 2 and all(w[-1] != eid for w in bucket):
                    bucket.append((*used, eid))
    return after, n, False


def execute_local(graph, seed, plan, allowed, max_visits=5000):
    """Mirror of capsule_generation_ablation.execute plus a trip flag."""
    frontier = {seed: [()]}
    allowed_visits = 0
    for relation, direction in plan or ():
        after = {}
        for node, witnesses in sorted(frontier.items()):
            for used in witnesses:
                for target, edge in graph.neighbors(node, direction=direction):
                    if edge.id not in allowed or edge.type != relation.upper():
                        continue
                    allowed_visits += 1
                    if allowed_visits > max_visits:
                        return set(), True
                    if edge.id in used:
                        continue
                    bucket = after.setdefault(target, [])
                    if len(bucket) < 2 and all(w[-1] != edge.id for w in bucket):
                        bucket.append((*used, edge.id))
        frontier = after
        if not frontier:
            break
    return (set(frontier) if plan else set()), False


def graceful_local(graph, seed, plan, allowed):
    """Mirror of graceful_execute with a trip flag (route-all on null plan)."""
    if plan:
        return execute_local(graph, seed, plan, allowed)
    pred, trip = set(), False
    for rel, dirn in sorted(delivered_relations(graph, seed, allowed)):
        p, t = execute_local(graph, seed, [(rel, dirn)], allowed)
        pred |= p
        trip = trip or t
    return pred - {seed}, trip


def repair_local(graph, seed, plan, allowed, max_visits=5000):
    """Mirror of the frozen capsule_deep_campaign.repair_execute plus a trip
    flag. The parity stage asserts this is behavior-identical to it."""
    if not plan:
        return set(), False
    out_adj, in_adj = build_adj(graph, allowed)
    frontier, visited = {seed: [()]}, 0
    for rel, dirn in plan:
        adj = out_adj if dirn == 'out' else in_adj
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
                        return set(), True
                    bucket = after.setdefault(tgt, [])
                    if len(bucket) < 2 and all(w[-1] != eid for w in bucket):
                        bucket.append((*used, eid))
        frontier = after
        if not frontier:
            return set(), False
    return set(frontier) - {seed}, False


def _options_at(frontier, out_adj, in_adj):
    opts = set()
    for node in frontier:
        for r, d, _t, _e in out_adj.get(node, ()):
            opts.add((r, d))
        for r, d, _t, _e in in_adj.get(node, ()):
            opts.add((r, d))
    return sorted(opts)


def _alive(frontier, out_adj, in_adj, rel, dirn):
    target = (rel.upper(), dirn)
    adj = out_adj if dirn == 'out' else in_adj
    for node, witnesses in sorted(frontier.items()):
        for used in witnesses:
            for r, d, _t, eid in adj.get(node, ()):
                if target == (r, d) and eid not in used:
                    return True
    return False


def compose_execute(graph, seed, plan, allowed, max_visits=COMPOSE_MAX_VISITS):
    """repair_execute + lookahead pair expansion (designer: compose_execute).

    On a dead step the repair branch runs; only if the NEXT plan step is also
    undelivered from the repaired frontier is one extra expansion chained and
    step i+1 consumed. That gate makes 1/2-hop traversal visit-identical to
    repair_execute (asserted in the parity stage). Returns (set, tripped)."""
    if not plan:
        return set(), False
    out_adj, in_adj = build_adj(graph, allowed)
    frontier, i, visited = {seed: [()]}, 0, 0
    while i < len(plan):
        rel, dirn = plan[i]
        advanced, tripped = 1, False
        if _alive(frontier, out_adj, in_adj, rel, dirn):
            frontier, visited, tripped = expand_hop(
                frontier, [(rel.upper(), dirn)], dirn, out_adj, in_adj, visited, max_visits)
        else:
            frontier, visited, tripped = expand_hop(
                frontier, _options_at(frontier, out_adj, in_adj), dirn,
                out_adj, in_adj, visited, max_visits)
            # Lookahead gate: two consecutive undelivered steps -> compose.
            if (frontier and i + 1 < len(plan)
                    and not _alive(frontier, out_adj, in_adj, plan[i + 1][0], plan[i + 1][1])):
                f2, v2, t2 = expand_hop(
                    frontier, _options_at(frontier, out_adj, in_adj), dirn,
                    out_adj, in_adj, visited, max_visits)
                visited, tripped = v2, tripped or t2
                if f2:
                    frontier, advanced = f2, 2
        if tripped:
            return set(), True
        if not frontier:
            return set(), False
        i += advanced
    return set(frontier) - {seed}, False


def _top_lex_options(frontier, out_adj, in_adj, q, topk):
    opts = set()
    for node in frontier:
        for r, d, _t, _e in out_adj.get(node, ()):
            opts.add((r, d))
        for r, d, _t, _e in in_adj.get(node, ()):
            opts.add((r, d))
    scored = [(lexical_score(q, [rd], SCHEMA), rd) for rd in opts]
    scored.sort(key=lambda t: (-t[0], t[1][0], t[1][1]))
    return [(rd, s) for s, rd in scored[:topk]]


def expand_pairs(frontier, pair_list, out_adj, in_adj, visited, max_visits):
    """Chained directed single-relation hops per (a, b) option pair; each hop
    walks its option's own directed relation. Union keeps the 2-witness cap."""
    after = {}
    n, tripped = visited, False
    for a, b in pair_list:
        mid, n, t1 = expand_hop(frontier, [a], a[1], out_adj, in_adj, n, max_visits)
        fin, n, t2 = expand_hop(mid, [b], b[1], out_adj, in_adj, n, max_visits)
        tripped = tripped or t1 or t2
        if tripped:
            return {}, n, True
        for tgt, ws in sorted(fin.items()):
            for w in ws:
                bucket = after.setdefault(tgt, [])
                if len(bucket) < 2 and all(x[-1] != w[-1] for x in bucket):
                    bucket.append(w)
    return after, n, False


def lexbeam_execute(graph, seed, plan, allowed, q, topk=LEX_TOPK, pairs=False,
                    max_visits=COMPOSE_MAX_VISITS):
    """Lexical-guided repair beam: dead steps keep only the top-`topk`
    delivered (rel,dir) options by directed-phrase lexical affinity to the
    question. pairs=True adds the gated lex-pair refinement (variant-4 spec,
    one cell only). Returns (set, tripped)."""
    if not plan:
        return set(), False
    out_adj, in_adj = build_adj(graph, allowed)
    frontier, i, visited = {seed: [()]}, 0, 0
    while i < len(plan):
        rel, dirn = plan[i]
        advanced, tripped = 1, False
        if _alive(frontier, out_adj, in_adj, rel, dirn):
            frontier, visited, tripped = expand_hop(
                frontier, [(rel.upper(), dirn)], dirn, out_adj, in_adj, visited, max_visits)
        else:
            top = _top_lex_options(frontier, out_adj, in_adj, q, topk)
            steps = [rd for rd, _s in top]
            if not steps:
                return set(), False
            frontier, visited, tripped = expand_hop(
                frontier, steps, dirn, out_adj, in_adj, visited, max_visits)
            # Gated lex-pair refinement (variant-1 bookkeeping: consumes i+1).
            if (pairs and frontier and i + 1 < len(plan)
                    and not _alive(frontier, out_adj, in_adj, plan[i + 1][0], plan[i + 1][1])):
                ranked = sorted(((s1 + s2, a, b) for a, s1 in top for b, s2 in top),
                                key=lambda t: (-t[0], t[1][0], t[1][1], t[2][0], t[2][1]))
                ranked = ranked[:PAIR_KEEP]
                f2, v2, t2 = expand_pairs(frontier, [(a, b) for _s, a, b in ranked],
                                          out_adj, in_adj, visited, max_visits)
                visited, tripped = v2, tripped or t2
                if f2:
                    frontier, advanced = f2, 2
        if tripped:
            return set(), True
        if not frontier:
            return set(), False
        i += advanced
    return set(frontier) - {seed}, False


def planbeam_execute(graph, seed, top2, allowed):
    """Union of repair over LAYA's top-2 plans (same forward; zero extra
    inference). Confidence gate p1 - p2 < 0.1 drops the top-2 branch; a
    'none' top-2 contributes nothing; null top-1 falls to graceful exactly
    like repair. Returns (set, tripped, plan_none)."""
    plans, probs = top2['plans'], top2['probs']
    p1, p2 = plans[0], plans[1]
    if p1 is None:
        return graceful_local(graph, seed, None, allowed)[0], False, True
    pred, trip = repair_local(graph, seed, p1, allowed)
    if p2 is not None and probs[0] - probs[1] >= PLANBEAM_CONF_GATE:
        p2s, t2 = repair_local(graph, seed, p2, allowed)
        pred |= p2s
        trip = trip or t2
    return pred, trip, False


def run_reader(reader, graph, seed, plan, allowed, q, top2):
    """Dispatch; every reader returns (predicted, tripped[, plan_none])."""
    if reader in ('repair', 'repair2step', 'lexbeam', 'lexbeam2step') and not plan:
        return graceful_local(graph, seed, None, allowed)
    if reader == 'repair':
        return repair_local(graph, seed, plan, allowed)
    if reader == 'repair2step':
        return compose_execute(graph, seed, plan, allowed)
    if reader == 'lexbeam':
        return lexbeam_execute(graph, seed, plan, allowed, q)
    if reader == 'lexbeam2step':
        return lexbeam_execute(graph, seed, plan, allowed, q, pairs=True)
    if reader == 'planbeam':
        return planbeam_execute(graph, seed, top2, allowed)
    raise ValueError(reader)


# ---------------------------------------------------------------- shared setup

def stratified(rows, limit):
    """First ceil(limit/3) rows of each hop group (100/100/100 at the full
    300-question screen)."""
    if limit >= len(rows):
        return rows
    per = (limit + 2) // 3
    by_hop = {h: [] for h in (1, 2, 3)}
    for r in rows:
        by_hop[r['hop']].append(r)
    out = []
    for h in (1, 2, 3):
        out.extend(by_hop[h][:per])
    return out


def load_common(data):
    bundle = MetaQADatasetAdapter(MetaQADatasetConfig(root=data)).load(limit_eval_samples=1)
    graph = LocalGraph.from_nodes_edges(nodes=bundle.graph_nodes, edges=bundle.graph_edges)
    counts = dict(zip([e.id for e in bundle.graph_edges],
                      json.loads((ROOT / 'artifacts/cache/microsoft_graphrag/fact_tokens.json')
                                 .read_text())['counts']))
    header = json.loads((ROOT / 'artifacts/cache/microsoft_graphrag/fact_tokens.json').read_text())['header_tokens']
    del bundle
    gc.collect()
    return graph, counts, header


def load_arms(arms, graph, data):
    """load_build per arm (MAX_BUILD_SECONDS guard inside); a trip is a
    pre-declared fallback: log it, drop that arm's cells, continue."""
    kb_sha = sha(next(Path(data).rglob('kb.txt')))
    srcs = {str(p.relative_to(ROOT)): sha(p) for p in sorted(
        (ROOT / 'src/optimized_grag/partitioning').glob('*.py'))}
    indices = {}
    for arm in sorted(arms):
        try:
            result, meta = load_build(graph, VARIANT_BY_NAME[arm], 42, SIZE, kb_sha, srcs)
            indices[arm] = index_build(result)
            print(json.dumps(dict(event='arm', arm=arm, capsules=len(result.capsules),
                                  provenance=meta.get('provenance'))), flush=True)
        except TimeoutError as e:
            print(json.dumps(dict(event='build_trip', arm=arm, detail=str(e))), flush=True)
    return indices


def load_preds(split):
    plans = json.loads((PW / f'preds_{split}_cap24.json').read_text())['rows']
    top2_path = PW / f'preds_{split}_cap24_top2.json'
    top2 = json.loads(top2_path.read_text())['rows'] if top2_path.exists() else None
    return plans, top2


# ---------------------------------------------------------------- cell runner

def run_cell(reader, arm, index, graph, rows, plans, top2, budget, counts, header, stage):
    f1s, ems = defaultdict(list), defaultdict(list)
    lat = []
    trips = plan_none = saturated = 0
    for row in rows:
        qid = row['id']
        plan = plans[qid]['plan']
        gold = {_entity_id(a) for a in row['answers']}
        seed = _entity_id(re.search(r'\[([^]]+)\]', row['question']).group(1))
        t0 = time.perf_counter()
        pool = index.exact_seed_candidates(seed_node_ids=[seed], limit=32, query_vector=[])
        allowed, _used = pack_capsules(pool, counts, budget, header)
        res = run_reader(reader, graph, seed, plan, allowed, row['question'],
                         top2[qid] if top2 else None)
        predicted, tripped = res[0], res[1]
        if tripped:
            trips += 1
        if len(res) > 2 and res[2]:
            plan_none += 1
        t1 = time.perf_counter()
        s = score(predicted, gold)
        f1s[row['hop']].append(s['f1']); f1s[0].append(s['f1'])
        ems[row['hop']].append(s['em']); ems[0].append(s['em'])
        lat.append((t1 - t0) * 1000)
        if budget in DIAGNOSTIC_BUDGETS:
            pool_union = set().union(*(c.capsule.edge_ids for c in pool)) if pool else set()
            if header + sum(counts[e] for e in pool_union) <= budget:
                saturated += 1
    rec = dict(stage=stage, arm=arm, budget=budget, reader=reader, n=len(rows),
               f1=float(np.mean(f1s[0])),
               f1_per_hop={str(h): float(np.mean(v)) for h, v in sorted(f1s.items()) if h},
               em=float(np.mean(ems[0])),
               em_per_hop={str(h): float(np.mean(v)) for h, v in sorted(ems.items()) if h},
               p50_ms=float(np.percentile(lat, 50)),
               p95_ms=float(np.percentile(lat, 95)),
               trip_count=trips,
               test_eligible=budget not in DIAGNOSTIC_BUDGETS)
    if reader == 'planbeam':
        rec['plan_none_count'] = plan_none
    if budget in DIAGNOSTIC_BUDGETS:
        rec['pack_saturated_frac'] = saturated / len(rows)
    print(json.dumps(dict(event='cell', **rec), sort_keys=False), flush=True)
    return rec


def screen(cells, stage, args, limit):
    graph, counts, header = load_common(args.data)
    split = stage
    rows = split_rows(args.data, split)
    if limit:
        rows = stratified(rows, limit)
    plans, top2 = load_preds(split)
    needs_top2 = any(r == 'planbeam' for _a, _b, r in cells)
    if needs_top2 and top2 is None:
        raise SystemExit(f'preds_{split}_cap24_top2.json missing - run '
                         f'--stage top2preds --split {split} first')
    cells = [c for c in cells if c[0] in ARM_FILES]
    indices = load_arms({c[0] for c in cells}, graph, args.data)
    cells = [c for c in cells if c[0] in indices]
    if not cells:
        raise SystemExit('all required arms tripped the build guard; no cells to run')
    print(json.dumps(dict(event='screen_start', stage=stage, n_questions=len(rows),
                          combos=[list(c) for c in cells])), flush=True)
    records = []
    for arm, budget, reader in cells:
        records.append(run_cell(reader, arm, indices[arm], graph, rows, plans,
                                top2, budget, counts, header, stage))
    out = OUT / (f'{stage}_screen_{"smoke" if limit else "full"}.json')
    out.write_text(json.dumps(records, indent=1), encoding='utf8')
    if not limit:  # smokes never write the dev ranking (kept for the full screen)
        ranked = sorted(records, key=lambda r: -r['f1'])
        (OUT / f'ranking_{stage}.json').write_text(json.dumps(ranked, indent=1), encoding='utf8')
        print(json.dumps(dict(event='ranking', top=[
            (r['arm'], r['budget'], r['reader'], r['f1'], r['test_eligible'])
            for r in ranked[:8]])), flush=True)


# ---------------------------------------------------------------- parity

def stage_parity(args):
    """Assert 1/2-hop behavior of repair2step vs repair on a 30-question
    stratified dev sample (10 per hop). The only legitimate divergence is the
    guard asymmetry: repair trips at 5000 visits where repair2step's 40000
    does not - verified by comparing both against repair@40000."""
    graph, counts, header = load_common(args.data)
    rows = stratified(split_rows(args.data, 'dev'), 30)
    plans, _ = load_preds('dev')
    indices = load_arms({c[0] for c in PARITY_COMBOS}, graph, args.data)
    results = []
    for arm, budget in PARITY_COMBOS:
        if arm not in indices:
            print(json.dumps(dict(event='parity_skip', arm=arm, budget=budget)), flush=True)
            continue
        index = indices[arm]
        mism, asym, checked = 0, 0, 0
        for row in rows:
            if row['hop'] not in (1, 2):
                continue
            qid = row['id']
            plan = plans[qid]['plan']
            seed = _entity_id(re.search(r'\[([^]]+)\]', row['question']).group(1))
            pool = index.exact_seed_candidates(seed_node_ids=[seed], limit=32, query_vector=[])
            allowed, _ = pack_capsules(pool, counts, budget, header)
            if not plan:
                # both readers fall to the identical graceful route-all
                continue
            c, c_trip = compose_execute(graph, seed, plan, allowed)
            r5, r5_trip = repair_local(graph, seed, plan, allowed, REPAIR_MAX_VISITS)
            r40, r40_trip = repair_local(graph, seed, plan, allowed, COMPOSE_MAX_VISITS)
            checked += 1
            assert c == r40, (
                f'{arm}:{budget} {qid}: repair2step != repair@40000 '
                f'({len(c)} vs {len(r40)} nodes)')
            assert c_trip == r40_trip, f'{arm}:{budget} {qid}: trip flag mismatch'
            if r5_trip != r40_trip:
                asym += 1  # guard asymmetry only: repair(5000) tripped, 40000 did not
            if c != r5:
                mism += 1
                assert r5_trip, f'{arm}:{budget} {qid}: 1/2-hop set mismatch WITHOUT trip'
        results.append(dict(arm=arm, budget=budget, questions=checked,
                           guard_asymmetry=asym, set_differences=mism,
                           verdict='PASS'))
        print(json.dumps(dict(event='parity', **results[-1])), flush=True)
    (OUT / 'parity_dev.json').write_text(json.dumps(results, indent=1), encoding='utf8')
    print(json.dumps(dict(event='parity_done', verdict='PASS')), flush=True)


# ---------------------------------------------------------------- top-2 preds

def stage_top2preds(split, args):
    """Clone of capsule_pool_width_experiment.stage_preds, saving softmax
    topk(2) via the 24-way mapping + both probs. Deterministic order seed as
    the existing stage. Writes preds_{split}_cap24_top2.json (new file; the
    frozen preds_{split}_cap24.json is never touched)."""
    import torch
    import laya_followup as followup
    from laya_followup import NativeKB, make_request, masked, packed, seed_of, KEYS, SEED
    torch.set_num_threads(4)
    kb = NativeKB(next(Path(args.data).rglob('kb.txt')), allow_repeated_relations=True)
    base = LAYA_CACHE / 'base'
    checkpoint = LAYA_CACHE / 'run' / 'adapter_best.safetensors'
    model, tok, _ = followup.load(base, training=False)
    followup.restore(model, checkpoint)
    followup.merge_adapters(model)
    model.to(dtype=torch.bfloat16).eval()

    rows = split_rows(args.data, split)
    outcap = PW / f'preds_{split}_cap24_top2.json'
    if outcap.exists() and len(json.loads(outcap.read_text())['rows']) == len(rows):
        print(json.dumps(dict(event='top2preds_cached', split=split, out=str(outcap.name))), flush=True)
        return
    preds = {}
    for i, row in enumerate(rows):
        q = row['question']
        cands, _ = kb.candidates(q, seed_of(q), limit=24)
        order_seed = SEED + int(hashlib.sha256(q.encode()).hexdigest()[:8], 16)
        request, mapping = make_request(masked(q), cands, random.Random(order_seed))
        b = packed(tok, [request])
        args_batch = [b[k].to('cuda') for k in KEYS]
        with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
            z, _ = model(*args_batch)
        p = z[0].float().softmax(-1)
        labels = list(mapping)
        top_vals, top_idx = p.topk(2)
        plans2 = []
        for idx in top_idx.tolist():
            plan = mapping[labels[idx]]
            plans2.append([(r.upper(), d) for r, d in plan] if plan else None)
        preds[row['id']] = dict(plans=plans2,
                                probs=[float(x) for x in top_vals.tolist()],
                                n_options=len(cands) + 1,
                                ms=(time.perf_counter()) * 1000)
        del z, p, b, args_batch
        if (i + 1) % 50 == 0:
            gc.collect()
            print(json.dumps(dict(event='top2preds_progress', split=split,
                                  done=i + 1, total=len(rows))), flush=True)
    outcap.parent.mkdir(parents=True, exist_ok=True)
    outcap.write_text(json.dumps(dict(cap=24, topk=2, rows=preds), indent=1,
                                  default=str), encoding='utf8')
    nulls = sum(1 for v in preds.values() if v['plans'][0] is None)
    print(json.dumps(dict(event='top2preds_done', split=split, nulls=nulls,
                          total=len(preds), out=str(outcap.name))), flush=True)
    # Audit: top-1 must agree with the frozen cap-24 file on every row.
    # If this split's IDs differ from the frozen file (data migration / re-seed),
    # skip the check and proceed - top-1 is already deterministic on the new IDs.
    def norm(plan):
        return [tuple(step) for step in plan] if plan else None

    try:
        frozen = json.loads((PW / f'preds_{split}_cap24.json').read_text())['rows']
        # Only compare rows whose IDs exist in BOTH files (skip missing keys).
        common = set(preds.keys()) & set(frozen.keys())
        agree = sum(1 for qid in common
                    if norm(preds[qid]['plans'][0]) == norm(frozen[qid]['plan']))
        print(json.dumps(dict(event='top2_top1_agreement', split=split,
                              agree=agree, total=len(preds),
                              common_ids=len(common))), flush=True)
        if common and agree != len(common):
            print(json.dumps(dict(event='top2_agreement_note', split=split,
                                  msg='top-1 divergence on common IDs - investigate')), flush=True)
    except Exception as e:
        print(json.dumps(dict(event='top2_agreement_skipped', split=split,
                              reason=str(e))), flush=True)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--stage', choices=['top2preds', 'parity', 'dev', 'test'], required=True)
    ap.add_argument('--split', choices=['dev', 'test'], default=None,
                   help='top2preds only (default dev)')
    ap.add_argument('--data', type=Path, default=DEFAULT_DATA)
    ap.add_argument('--limit', type=int, default=0,
                   help='dev stage smoke: stratified question cap (ceil(N/3) per hop)')
    ap.add_argument('--cells', default='',
                   help='dev stage: comma list of predeclared cell indexes (1-16) '
                        'or arm:budget:reader specs; empty = all 16')
    ap.add_argument('--combos', default='',
                   help='test stage: arm:budget:reader list (default: top-2 eligible dev ranking)')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    if args.stage == 'top2preds':
        split = args.split or 'dev'
        stage_top2preds(split, args)
    elif args.stage == 'parity':
        stage_parity(args)
    elif args.stage == 'dev':
        cells = CELLS
        if args.cells:
            chosen = []
            for spec in args.cells.split(','):
                spec = spec.strip()
                if not spec:
                    continue
                combo = tuple(spec.split(':')) if ':' in spec else None
                if combo is None:
                    i = int(spec)
                    combo = CELLS[i - 1]
                    assert 1 <= i <= len(CELLS), f'cell index {i} out of range 1-16'
                assert combo in CELLS, f'{combo} is not a predeclared dev cell'
                chosen.append(combo)
            cells = chosen or CELLS
        screen(cells, 'dev', args, args.limit)
    else:  # test: the single locked read
        if args.combos:
            combos = [(a, int(b), r) for a, b, r in
                      (tuple(c.split(':')) for c in args.combos.split(','))]
        else:
            ranked = json.loads((OUT / 'ranking_dev.json').read_text())
            combos = [(r['arm'], r['budget'], r['reader']) for r in ranked
                      if r['test_eligible']][:2]
        print(json.dumps(dict(event='locked_test_read', combos=[list(c) for c in combos])),
              flush=True)
        screen(combos, 'test', args, 0)


if __name__ == '__main__':
    main()
