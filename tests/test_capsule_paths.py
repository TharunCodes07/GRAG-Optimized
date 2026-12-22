"""Synthetic evidence, bounds, deterministic routing and selection-lock tests."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from src.optimized_grag.retrieval.capsule_paths import (
    LIMITS, audit_delivery, build_metadata, pack_paths, retrieve, validate_plan)
from benchmark_capsule_paths import (choose, object_sha, validate_lock, validate_rows)
from score_microsoft_comparison import pack_capsules


def edge(eid, source, target, rel='R'):
    return NS(id=eid, source_id=source, target_id=target, type=rel)


def capsule(cid, edges):
    return NS(id=cid, edges=edges, edge_ids={e.id for e in edges},
              node_ids={n for e in edges for n in (e.source_id, e.target_id)})


class Index:
    def __init__(self, pool):
        self.pool = [NS(capsule=c) for c in pool]

    def exact_seed_candidates(self, **kwargs):
        assert kwargs == dict(seed_node_ids=['S'], limit=32, query_vector=[])
        return self.pool

    def neighbors(self, *args, **kwargs):
        raise AssertionError('Global adjacency forbidden')


def run(caps, pool, plan=(('R', 'out'), ('R', 'out')), mode='P',
        costs=None, budget=50, limits=LIMITS):
    costs = costs or {e.id: 2 for c in caps for e in c.edges}
    metadata = build_metadata(caps, costs)
    result = retrieve(Index(pool), 'S', plan, metadata, costs, 7, budget,
                      mode, pack_capsules, limits=limits)
    audit_delivery(result, metadata, costs, 7, budget)
    return result, metadata


def test_overlapping_capsules_complete_path_that_whole_capsules_cannot_fit():
    a, b = edge('a', 'S', 'A'), edge('b', 'A', 'Z')
    junk = edge('j', 'X', 'Y', 'J')
    caps = [capsule('c1', [a, junk]), capsule('c2', [a, b, junk])]
    costs = {'a': 2, 'b': 3, 'j': 100}
    result, _ = run(caps, caps, costs=costs, budget=12)
    assert result.allowed == {'a', 'b'} and result.tokens == 12
    assert result.sources == {'a': 'c1', 'b': 'c2'}
    assert result.counters['opened_memberships'] == 5
    result, _ = run(caps, caps, costs=costs, budget=11)
    assert result.allowed == set() and result.counters['fallback'] == 'no_fit'


def test_packing_second_pass_skip_and_shared_costs_without_prefixes():
    paths = {'A': [('a', 'b')], 'B': [('x', 'y')], 'C': [('a', 'c')]}
    allowed, tokens = pack_paths(paths, dict(a=2, b=2, c=3, x=5, y=5), 7, 14)
    assert allowed == {'a', 'b', 'c'} and tokens == 14
    # Cheaper first witness per endpoint; an infeasible standalone witness is skipped.
    allowed, tokens = pack_paths({'A': [('x', 'y'), ('a', 'b')], 'B': [('a', 'c')]},
                                dict(a=2, b=2, c=3, x=5, y=5), 7, 14)
    assert allowed == {'a', 'b', 'c'} and tokens == 14


def test_bridge_nonempty_frontier_and_capsule_only_provenance():
    a, b, c = edge('a', 'S', 'A'), edge('b', 'A', 'X'), edge('c', 'A', 'Y')
    wrong = edge('wrong', 'Z', 'A')
    # Only B may open c1; fourth-ranked decoy will never expose a KB-only edge.
    caps = [capsule('c0', [a, b, wrong]), capsule('c1', [c])]
    p, _ = run(caps, caps[:1])
    bres, meta = run(caps, caps[:1], mode='B')
    assert p.allowed == {'a', 'b'}
    assert bres.allowed == {'a', 'b', 'c'} and 'wrong' not in bres.allowed
    assert bres.counters['extra_capsules'] == 1
    assert bres.admitted == ['c0', 'c1']  # duplicate c0 requests do not count
    assert bres.sources['c'] == 'c1'
    assert all(e in meta.capsules[cid].edge_ids for e, cid in bres.sources.items())
    assert all(isinstance(cid, str) for values in meta.postings.values() for cid in values)
    # A capsule not selected by bounded rank cannot contribute evidence.
    caps += [capsule(f'c{i}', [edge(f'e{i}', 'A', f'Z{i}')]) for i in range(2, 6)]
    bres, _ = run(caps, caps[:1], mode='B')
    assert 'e5' not in bres.allowed and 'c5' not in bres.admitted


def test_reverse_repeated_relations_cycles_two_witnesses_seed_excluded():
    caps = [capsule('c', [edge('a', 'A', 'S'), edge('b', 'A', 'B'),
                           edge('c', 'C', 'S'), edge('d', 'C', 'B')])]
    result, _ = run(caps, caps, plan=(('R', 'in'), ('R', 'out')))
    assert set(result.witnesses) == {'B'}
    assert len(result.witnesses['B']) == 2
    assert result.allowed == {'a', 'b', 'c', 'd'}
    assert all(len(w) == len(set(w)) for ws in result.witnesses.values() for w in ws)


@pytest.mark.parametrize('plan', [None, [('R', 'out')], [('Q', 'out'), ('R', 'out')]])
def test_control_fallback_preserves_lexical_repair_evidence(plan):
    caps = [capsule('c', [edge('a', 'S', 'A'), edge('b', 'A', 'B')])]
    control, _ = run(caps, caps, plan=plan, mode='C')
    for mode in ('P', 'B'):
        result, _ = run(caps, caps, plan=plan, mode=mode)
        assert result.allowed == control.allowed and result.tokens == control.tokens


@pytest.mark.parametrize('setting,value,reason', [
    ('frontier', 1, 'frontier'), ('inspections', 1, 'inspections'),
    ('initial', 0, 'initial_capsules'), ('steps', 1, 'steps'),
    ('memberships', 1, 'memberships'), ('posting_step2', 1, 'posting_requests'),
    ('posting_step3', 0, 'posting_requests'),
])
def test_hard_limits_discard_partial_results(setting, value, reason):
    caps = [capsule('c', [edge('a', 'S', 'A'), edge('b', 'S', 'B'),
                          edge('c', 'A', 'Z'), edge('d', 'B', 'Z'), edge('e', 'Z', 'Q')])]
    plan = [('R', 'out')] * 3
    control, _ = run(caps, caps, plan=plan, mode='C')
    result, _ = run(caps, caps, plan=plan, mode='B', limits=replace(LIMITS, **{setting: value}))
    assert result.counters['hard_trip'] == reason
    assert result.allowed == control.allowed and result.witnesses == {}
    assert result.counters['fallback'] == 'hard_trip'


def test_pair_counter_includes_rejected_repeated_edges():
    caps = [capsule('c', [edge('a', 'S', 'A')])]
    result, _ = run(caps, caps, plan=[('R', 'out'), ('R', 'in')], limits=replace(LIMITS, inspections=1))
    assert result.counters['hard_trip'] == 'inspections'
    assert result.counters['inspected_pairs'] == 1


def test_rank_round_fairness_saturation_and_shuffled_ties():
    initial = capsule('initial', [edge('a', 'S', 'A'), edge('b', 'S', 'B')])
    extras = [capsule('a0', [edge('c', 'A', 'Y')]), capsule('a1', [edge('d', 'A', 'Z')]),
              capsule('b0', [edge('e', 'B', 'X')])]
    caps = [initial] + extras
    first, _ = run(caps, [initial], mode='B', limits=replace(LIMITS, extra=2))
    second, _ = run(list(reversed(caps)), [initial], mode='B', limits=replace(LIMITS, extra=2))
    assert first.admitted == ['initial', 'a0', 'b0']
    assert first.allowed == {'a', 'b', 'c', 'e'}
    assert first.counters['extra_saturated'] and not first.counters['hard_trip']
    assert first.allowed == second.allowed and first.sources == second.sources
    assert first.counters['extra_capsules'] == 2


def test_no_annotations_or_id_inputs_and_candidate_audit_separate_from_selected():
    caps = [capsule('c', [edge('a', 'S', 'A'), edge('b', 'A', 'B'), edge('j', 'J', 'K', 'J')])]
    rows = [dict(id='one', hop=3, answers=['B'], scoring_only_plan=[('GOLD', 'in')]),
            dict(id='mutated', hop=1, answers=['WRONG'], scoring_only_plan=None)]
    results = [run(caps, caps)[0] for _ in rows]
    assert results[0].allowed == results[1].allowed == {'a', 'b'}
    meta = build_metadata(caps, {e.id: 2 for c in caps for e in c.edges})
    audit = audit_delivery(results[0], meta, {'a': 2, 'b': 2, 'j': 2}, 7, 50)
    assert audit['candidate_facts'] == 3 and len(results[0].allowed) == 2
    results[0].tokens += 1
    with pytest.raises(AssertionError):
        audit_delivery(results[0], meta, {'a': 2, 'b': 2, 'j': 2}, 7, 50)


@pytest.mark.parametrize('plan', [[], [('R', 'sideways')], [('R', 'out')] * 4, 'bad', [['R']]])
def test_malformed_plans_rejected(plan):
    with pytest.raises(ValueError):
        validate_plan(plan)


def test_metadata_validates_consistency_and_excludes_kb_only_facts():
    caps = [capsule('c', [edge('a', 'S', 'A')])]
    meta = build_metadata(caps, {'a': 2, 'kb_only': 2}, graph_edges={'a': caps[0].edges[0], 'kb_only': edge('kb_only', 'S', 'X')})
    assert set(meta.signatures) == {'a'}
    with pytest.raises(ValueError):
        build_metadata(caps * 2, {'a': 2})
    with pytest.raises(ValueError):
        build_metadata(caps, {'a': -1})
    with pytest.raises(ValueError):
        build_metadata(caps, {'a': 2}, graph_edges={'a': edge('a', 'X', 'A')})


def test_hash_seed_determinism():
    import os
    source = """
import json
from types import SimpleNamespace as N
from src.optimized_grag.retrieval.capsule_paths import pack_paths
import sys
sys.path.insert(0, 'tests')
from test_capsule_paths import capsule, edge, run
paths = {n: [('a', n)] for n in {'b', 'c', 'd'}}
a,t=pack_paths(paths,dict(a=2,b=2,c=2,d=2),7,13)
initial=capsule('initial',[edge(n,'S',n.upper()) for n in {'a','b'}])
caps=[initial]+[capsule(n,[edge(n+'e',n.upper(),'Z')]) for n in {'a','b'}]
d,_=run(caps,[initial],mode='B')
print(json.dumps([sorted(a),t,sorted(d.allowed),sorted(d.sources.items()),d.counters]))
"""
    values = [subprocess.check_output([sys.executable, '-c', source], cwd=ROOT,
                                     env=dict(os.environ, PYTHONHASHSEED=str(seed)), text=True)
              for seed in (0, 1, 97)]
    assert len(set(values)) == 1


def test_reject_missing_duplicate_ids_and_stale_lock():
    rows = [dict(id=str(i), hop=i // 100 + 1) for i in range(300)]
    plans = {r['id']: dict(plan=None) for r in rows}
    assert len(validate_rows(rows, plans)) == 300
    with pytest.raises(ValueError):
        validate_rows(rows[:-1] + [rows[0]], plans)
    with pytest.raises(ValueError):
        validate_rows(rows, {})
    current = {'code': 'a'}
    lock = dict(fingerprints=current, dev_results_sha256='dev', frozen_before_test=True,
                test_eligible=True, selection=dict(winner='B'))
    lock['lock_sha256'] = object_sha(lock)
    validate_lock(lock, current, 'dev')
    with pytest.raises(ValueError):
        validate_lock(lock, {'code': 'changed'}, 'dev')
    with pytest.raises(ValueError):
        validate_lock(lock, current, 'changed_dev')
    with pytest.raises((ValueError, KeyError)):
        validate_lock({}, current, 'dev')


def test_predeclared_selection_accuracy_latency_and_trip_gates():
    summary = []
    for mode in ('C', 'P', 'B'):
        for hop in (0, 1, 2, 3):
            summary.append(dict(approach=mode, hop=hop, f1=.70 if mode != 'C' else .65,
                em=.6, total_ms_p50=10., total_ms_p95=20., hard_trip_count=0,
                budget_violations=0, provenance_violations=0, determinism_violations=0,
                reader_overflow_count=0))
    assert choose(summary)['winner'] == 'P'
    next(r for r in summary if r['approach'] == 'B' and r['hop'] == 3)['f1'] = .72
    assert choose(summary)['winner'] == 'B'
    for row in summary:
        if row['approach'] in ('P', 'B') and row['hop'] == 0:
            row['total_ms_p50'] = 16.
    assert choose(summary)['winner'] == 'C'
