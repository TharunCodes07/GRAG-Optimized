"""Predeclared C/P/B DEV screen, immutable selection lock, paired test regression.

All routing uses only resolved seed, frozen top-1 plan and capsule evidence.
All preparation, scoring, hashing, provenance unions and disk writes are untimed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import pickle
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from src.optimized_grag.retrieval.capsule_paths import (
    LIMITS, audit_delivery, build_metadata, retrieve, validate_plan)

DATA = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')
BUILD = ROOT / 'artifacts/cache/capsule_size_study/build_deep_h5_900_3200b30_42.pkl'
COSTS = ROOT / 'artifacts/cache/microsoft_graphrag/fact_tokens.json'
MATCHED = ROOT / 'artifacts/cache/hop_depth_indexed'
RULE = dict(three_hop_f1=.6500, overall_f1_at_least_C=True,
            overall_em_at_least_C=True, short_hop_f1_tolerance=.005,
            total_p50_ratio=1.5, total_p95_ratio=2., total_p95_ceiling_ms=150.,
            B_gain_over_P=.0100, zero_violations=True, zero_reader_overflows=True,
            choose='B if both pass and B-P >= .0100; otherwise P if passing; else B if passing; else C')
CONFIG = dict(budget=32000, seed_candidates=32, limits=asdict(LIMITS),
              reader='lexbeam', plans='LAYA cap24 top1', modes=['C', 'P', 'B'],
              passes=3, order=[['C', 'P', 'B'], ['P', 'B', 'C'], ['B', 'C', 'P']],
              routing='predicted length only; null/one-step use C',
              rule=RULE)
REFERENCE = dict(build='86481a760d8a73ebec9ce50a981b3496a61b6e56ebf5b57d9d6e7f4a6a953502',
                 costs='8739230e1e3382a32a5309b6bbb12c4b49eb0a926b2136c73f5c013d5684d000',
                 dev_plans='cd9dc13e83754e58fad2e5197df831e89d4debeb573676c653a3640be36ced7c')


def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def object_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2), encoding='utf8')


def event(name, **values):
    print(json.dumps(dict(event=name, **values)), flush=True)


def fingerprints(data):
    code = ['scripts/benchmark_capsule_paths.py',
            'src/optimized_grag/retrieval/capsule_paths.py',
            'src/optimized_grag/retrieval/capsule_index.py',
            'scripts/capsule_3hop_campaign.py', 'scripts/capsule_generation_ablation.py',
            'scripts/capsule_pool_width_experiment.py', 'scripts/capsule_size_study.py',
            'scripts/score_microsoft_comparison.py', 'scripts/capsule_deep_campaign.py',
            'scripts/laya_path_pilot.py', 'src/adapters/datasets/metaqa.py',
            'tests/test_capsule_paths.py']
    inputs = dict(build=sha(BUILD), costs=sha(COSTS), kb=sha(next(data.rglob('kb.txt'))),
                  dev_plans=sha(ROOT / 'artifacts/cache/capsule_pool_width/preds_dev_cap24.json'),
                  test_plans=sha(ROOT / 'artifacts/cache/capsule_pool_width/preds_test_cap24.json'),
                  matched_protocol=sha(MATCHED / 'protocol.json'))
    for key, expected in REFERENCE.items():
        if inputs[key] != expected:
            raise ValueError(f'Frozen input mismatch: {key}')
    return dict(inputs=inputs, code={p: sha(ROOT / p) for p in code}, config=CONFIG,
                decision_rule_sha256=object_sha(RULE))


def validate_rows(rows, plans, *, expected_ids=None):
    ids = [r['id'] for r in rows]
    if len(rows) != 300 or len(set(ids)) != 300 or Counter(r['hop'] for r in rows) != {1: 100, 2: 100, 3: 100}:
        raise ValueError('Require complete unique 300-ID matrix, 100/hop')
    if expected_ids is not None and ids != expected_ids:
        raise ValueError('Ordered IDs mismatch')
    if any(qid not in plans for qid in ids):
        raise ValueError('Missing cached ID')
    for qid in ids:
        validate_plan(plans[qid]['plan'])
    return ids


def load_plans(split):
    # Reject duplicate JSON object keys rather than silently accepting last wins.
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError('Duplicate cache ID/key')
            out[key] = value
        return out
    return json.loads((ROOT / f'artifacts/cache/capsule_pool_width/preds_{split}_cap24.json').read_text(),
                      object_pairs_hook=unique)['rows']


def memory_bytes():
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
                (n, ctypes.c_size_t) for n in ('PeakWorkingSetSize', 'WorkingSetSize',
                'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
                'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
        value = Counters()
        value.cb = ctypes.sizeof(value)
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        get_info = ctypes.windll.psapi.GetProcessMemoryInfo
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        if not get_info(kernel.GetCurrentProcess(), ctypes.byref(value), value.cb):
            raise OSError('GetProcessMemoryInfo failed')
        return dict(rss=value.WorkingSetSize, peak_rss=value.PeakWorkingSetSize)
    import resource
    return dict(rss=None, peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)


def setup(data):
    from capsule_3hop_campaign import load_common
    from capsule_generation_ablation import index_build
    start = time.perf_counter()
    graph, costs, header = load_common(data)  # adapter's incidental QA split is train
    assert header == 7
    with BUILD.open('rb') as handle:
        result = pickle.load(handle)  # direct read only; no build-on-miss
    index = index_build(result)
    before = memory_bytes()
    aux_start = time.perf_counter()
    metadata = build_metadata(result.capsules, costs, graph_edges=graph.edges)
    aux_seconds = time.perf_counter() - aux_start
    after = memory_bytes()
    audit = metadata.build_audit
    assert audit['capsules'] == 3553 and audit['memberships'] == 2909763
    assert audit['max_capsule_edges'] <= 3200 and audit['max_seed_memberships'] <= 3505
    degree = max(map(len, result.supergraph.adjacency.values()))
    assert degree <= 854
    audit.update(auxiliary_build_seconds=aux_seconds, rss_before_bytes=before['rss'],
                 rss_after_bytes=after['rss'], process_peak_rss_bytes=after['peak_rss'],
                 incremental_rss_bytes=(after['rss'] - before['rss']) if before['rss'] is not None else None,
                 max_supergraph_degree=degree, total_preparation_seconds=time.perf_counter() - start,
                 seed_index='Unchanged exact_seed_candidates; scans incident facts in seed memberships and pushes supergraph neighbors')
    event('offline_prepared', **audit)
    return graph, costs, header, index, metadata


def run_pass(rows, plans, modes, number, context, output, evidence_reference, audit_maps=None):
    from capsule_3hop_campaign import run_reader
    from capsule_generation_ablation import execute, score
    from score_microsoft_comparison import pack_capsules
    from src.adapters.datasets.metaqa import _entity_id
    graph, costs, header, index, metadata = context
    records = []
    if audit_maps is None:
        audit_maps = ({eid: i for i, eid in enumerate(graph.edges)},
                      {cid: i for i, cid in enumerate(sorted(metadata.capsules))})
    edge_positions, cap_positions = audit_maps
    for mode in modes:
        for i, row in enumerate(rows):
            seed = _entity_id(re.search(r'\[([^]]+)\]', row['question']).group(1))
            plan = plans[row['id']]['plan']
            start = time.perf_counter()
            delivery = retrieve(index, seed, plan, metadata, costs, header, 32000, mode, pack_capsules)
            retrieval_ms = (time.perf_counter() - start) * 1000
            start = time.perf_counter()
            prediction = run_reader('lexbeam', graph, seed, plan, delivery.allowed, row['question'], None)
            reader_ms = (time.perf_counter() - start) * 1000
            audit = audit_delivery(delivery, metadata, costs, header, 32000)
            if mode == 'C':
                parity, tokens = pack_capsules(delivery.pool, costs, 32000, header)
                assert parity == delivery.allowed and tokens == delivery.tokens
            facts = sorted([edge_positions[e], cap_positions[delivery.sources[e]]] for e in delivery.allowed)
            evidence_hash = object_sha(facts)
            prediction_hash = object_sha(sorted(prediction[0]))
            key = (mode, row['id'])
            value = (evidence_hash, prediction_hash)
            if key in evidence_reference:
                if evidence_reference[key] != value:
                    raise ValueError('Evidence/prediction determinism violation')
            else:
                evidence_reference[key] = value
            gold = {_entity_id(a) for a in row['answers']}
            strict = execute(graph, seed, plan, delivery.allowed)[0] if plan else set()
            rec = dict(id=row['id'], hop=row['hop'], approach=mode, pass_index=number,
                       retrieval_ms=retrieval_ms, reader_ms=reader_ms,
                       total_ms=retrieval_ms + reader_ms,
                       selected_facts=len(delivery.allowed), context_tokens=delivery.tokens,
                       f1=score(prediction[0], gold)['f1'], em=score(prediction[0], gold)['em'],
                       recall=score(prediction[0], gold)['recall'], strict_f1=score(strict, gold)['f1'],
                       overflow=bool(prediction[1]), evidence_sha256=evidence_hash,
                       prediction_sha256=prediction_hash, provenance_sha256=evidence_hash,
                       **audit, **delivery.counters)
            records.append(rec)
            if number == 0:
                with (output / 'evidence_audit.jsonl').open('a', encoding='utf8') as handle:
                    handle.write(json.dumps(dict(id=row['id'], mode=mode, facts=facts,
                                                 admitted=delivery.admitted), separators=(',', ':')) + '\n')
            if (i + 1) % 100 == 0:
                event('progress', pass_index=number, mode=mode, completed=i + 1)
        if len(rows) >= 100:
            event('cell_pass', pass_index=number, **summarize([r for r in records if r['approach'] == mode])[0])
    return records


def summarize(records, *, repeated=False):
    import numpy as np
    groups = defaultdict(list)
    for row in records:
        groups[row['approach'], 0].append(row)
        groups[row['approach'], row['hop']].append(row)
    summaries = []
    for (approach, hop), group in sorted(groups.items()):
        rec = dict(approach=approach, hop=hop, n=len({r['id'] for r in group}),
                   measured_rows=len(group), passes=len({r['pass_index'] for r in group}))
        for field in ('f1', 'em', 'strict_f1', 'recall', 'selected_facts', 'context_tokens', 'overflow'):
            rec[field] = float(np.mean([r[field] for r in group]))
        for field in ('candidate_facts', 'expanded_entities', 'admitted_capsules',
                      'opened_memberships', 'seed_memberships', 'extra_capsules', 'inspected_pairs',
                      'posting_requests_step2', 'posting_requests_step3'):
            rec[field + '_mean'] = float(np.mean([r[field] for r in group]))
            rec[field + '_max'] = max(r[field] for r in group)
        for field in ('retrieval_ms', 'reader_ms', 'total_ms'):
            for percentile in (50, 95):
                by_pass = [[r[field] for r in group if r['pass_index'] == p]
                           for p in sorted({r['pass_index'] for r in group})]
                rec[f'{field}_p{percentile}'] = float(np.median([
                    np.percentile(values, percentile) for values in by_pass]))
        rec['hard_trip_count'] = sum(bool(r['hard_trip']) for r in group)
        rec['reader_overflow_count'] = sum(r['overflow'] for r in group)
        rec['budget_violations'] = sum(r['budget_violations'] for r in group)
        rec['provenance_violations'] = sum(r['provenance_violations'] for r in group)
        rec['determinism_violations'] = 0  # run aborts on first mismatch
        rec['extra_saturation_count'] = sum(r['extra_saturated'] for r in group)
        rec['fallback_counts'] = dict(Counter(r['fallback'] for r in group if r['fallback']))
        summaries.append(rec)
    return summaries


def choose(summary):
    by = {(r['approach'], r['hop']): r for r in summary}
    control = by['C', 0]
    results = {}
    for mode in ('P', 'B'):
        r = by[mode, 0]
        checks = dict(three_hop_f1=by[mode, 3]['f1'] >= RULE['three_hop_f1'],
                      overall_f1=r['f1'] >= control['f1'] - 1e-12,
                      overall_em=r['em'] >= control['em'] - 1e-12,
                      one_hop_f1=by[mode, 1]['f1'] >= by['C', 1]['f1'] - .005 - 1e-12,
                      two_hop_f1=by[mode, 2]['f1'] >= by['C', 2]['f1'] - .005 - 1e-12,
                      total_p50=r['total_ms_p50'] <= 1.5 * control['total_ms_p50'],
                      total_p95=r['total_ms_p95'] <= min(2 * control['total_ms_p95'], 150),
                      no_violations=all(r[k] == 0 for k in ('hard_trip_count', 'budget_violations',
                          'provenance_violations', 'determinism_violations', 'reader_overflow_count')))
        results[mode] = dict(passed=all(checks.values()), checks=checks)
    winner = 'C'
    if results['P']['passed']:
        winner = 'P'
        if results['B']['passed'] and by['B', 3]['f1'] - by['P', 3]['f1'] >= .0100:
            winner = 'B'
    elif results['B']['passed']:
        winner = 'B'
    return dict(winner=winner, acceptance=results, rule=RULE)


def stage_dev(args):
    from capsule_pool_width_experiment import split_rows
    if args.output.exists():
        raise ValueError('DEV requires a fresh output directory')
    fingerprint = fingerprints(args.data)
    rows = split_rows(args.data, 'dev')
    plans = load_plans('dev')
    ids = validate_rows(rows, plans)
    args.output.mkdir(parents=True)
    dump(args.output / 'fingerprints.json', fingerprint)
    dump(args.output / 'dev_protocol.json', dict(ids=ids, ids_sha256=object_sha(ids),
         sample_sha256=object_sha(rows), config=CONFIG, test_answers_opened=False))
    context = setup(args.data)
    dump(args.output / 'offline_build.json', context[-1].build_audit)
    # Warm every code path without retaining pools, answers or delivered facts.
    from score_microsoft_comparison import pack_capsules
    from capsule_3hop_campaign import run_reader
    from src.adapters.datasets.metaqa import _entity_id
    for mode in CONFIG['modes']:
        for row in (rows[0], rows[100], rows[200]):
            seed = _entity_id(re.search(r'\[([^]]+)\]', row['question']).group(1))
            d = retrieve(context[3], seed, plans[row['id']]['plan'], context[4], context[1],
                         context[2], 32000, mode, pack_capsules)
            run_reader('lexbeam', context[0], seed, plans[row['id']]['plan'], d.allowed, row['question'], None)
    records, evidence_reference = [], {}
    for p, modes in enumerate(CONFIG['order']):
        new = run_pass(rows, plans, modes, p, context, args.output, evidence_reference)
        records.extend(new)
        dump(args.output / f'dev_pass{p}.json', new)
    expected = {(mode, qid, p) for mode in CONFIG['modes'] for qid in ids for p in range(3)}
    assert len(records) == len(expected) and {(r['approach'], r['id'], r['pass_index']) for r in records} == expected
    summary = summarize(records, repeated=True)
    by = {(r['approach'], r['hop']): r for r in summary}
    for hop, target in ((1, .92679), (2, .81590), (3, .50488)):
        assert abs(by['C', hop]['f1'] - target) < .00001, 'DEV C parity failed'
    assert fingerprint == fingerprints(args.data), 'Inputs/code changed during DEV'
    dump(args.output / 'dev_results.json', dict(protocol=json.loads((args.output / 'dev_protocol.json').read_text()),
         summary=summary, rows=records, selection=choose(summary), determinism_pairs=len(evidence_reference)))
    event('dev_complete', **choose(summary))


def stage_freeze(args):
    fingerprint = json.loads((args.output / 'fingerprints.json').read_text())
    assert fingerprint == fingerprints(args.data), 'Stale fingerprints'
    results = json.loads((args.output / 'dev_results.json').read_text())
    protocol = results['protocol']
    rows = results['rows']
    ids = protocol['ids']
    expected = {(mode, qid, p) for mode in CONFIG['modes'] for qid in ids for p in range(3)}
    assert len(ids) == len(set(ids)) == 300
    assert len(rows) == len(expected) and {(r['approach'], r['id'], r['pass_index']) for r in rows} == expected
    for mode in CONFIG['modes']:
        for qid in ids:
            group = [r for r in rows if r['id'] == qid and r['approach'] == mode]
            assert len({(r['evidence_sha256'], r['prediction_sha256']) for r in group}) == 1
    summary = summarize(rows, repeated=True)
    assert summary == results['summary']
    selection = choose(summary)
    lock = dict(fingerprints=fingerprint, dev_results_sha256=sha(args.output / 'dev_results.json'),
                dev_ids_sha256=object_sha(ids), selection=selection, dev_summary=summary,
                frozen_before_test=True, test_eligible=selection['winner'] != 'C')
    lock['lock_sha256'] = object_sha(lock)
    path = args.output / 'selection_lock.json'
    with path.open('x', encoding='utf8') as handle:
        json.dump(lock, handle, indent=2)
    write_report(args.output, lock)
    event('selection_frozen', lock=str(path), **selection)


def validate_lock(lock, current, dev_hash):
    payload = dict(lock)
    stored = payload.pop('lock_sha256')
    if (object_sha(payload) != stored or lock['fingerprints'] != current
            or lock['dev_results_sha256'] != dev_hash or not lock['frozen_before_test']
            or not lock['test_eligible'] or lock['selection']['winner'] not in ('P', 'B')):
        raise ValueError('Missing, stale, ineligible or invalid test lock')


def bootstrap(rows):
    import numpy as np
    by = {(r['approach'], r['id']): r for r in rows}
    selected = next(r['approach'] for r in rows if r['approach'] != 'C')
    rng = np.random.default_rng(6122617)
    result = []
    for hop in (0, 1, 2, 3):
        groups = [[r for r in rows if r['approach'] == 'C' and r['hop'] == h]
                  for h in ((1, 2, 3) if hop == 0 else (hop,))]
        rec = dict(hop=hop, bootstrap_replicates=10000, stratified_by_hop=True)
        for field in ('f1', 'em'):
            delta = [np.array([by[selected, r['id']][field] - r[field] for r in g]) for g in groups]
            draws = np.concatenate([d[rng.integers(0, len(d), (10000, len(d)))] for d in delta], axis=1).mean(axis=1)
            rec[field + '_delta'] = float(np.concatenate(delta).mean())
            rec[field + '_ci95'] = np.percentile(draws, [2.5, 97.5]).tolist()
        result.append(rec)
    return result


def stage_test(args):
    if args.lock is None:
        raise ValueError('Test requires --lock')
    lock = json.loads(args.lock.read_text())
    validate_lock(lock, fingerprints(args.data), sha(args.output / 'dev_results.json'))
    # Exclusive marker comes before opening the historically seen regression panel.
    with (args.output / 'test_started.json').open('x', encoding='utf8') as handle:
        json.dump(dict(lock_sha256=lock['lock_sha256'], winner=lock['selection']['winner']), handle)
    rows = json.loads((MATCHED / 'samples.json').read_text())
    protocol = json.loads((MATCHED / 'protocol.json').read_text())
    plans = load_plans('test')
    validate_rows(rows, plans, expected_ids=protocol['ids'])
    assert hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest() == protocol['sample_sha256']
    assert protocol['kb_sha256'] == lock['fingerprints']['inputs']['kb']
    assert protocol['plan_sha256'] == lock['fingerprints']['inputs']['test_plans']
    assert protocol['budget'] == 32000
    context = setup(args.data)
    import pandas as pd
    assert pd.read_parquet(ROOT / 'artifacts/cache/microsoft_graphrag/relationships.parquet')['id'].tolist() == list(context[0].edges)
    winner = lock['selection']['winner']
    # Paired per-query rotating order, one measured prediction for each system.
    from capsule_3hop_campaign import run_reader
    from score_microsoft_comparison import pack_capsules
    from src.adapters.datasets.metaqa import _entity_id
    from capsule_pool_width_experiment import split_rows
    warm_rows = split_rows(args.data, 'dev')
    warm_plans = load_plans('dev')
    for mode in ('C', winner):
        for row in (warm_rows[0], warm_rows[100], warm_rows[200]):
            seed = _entity_id(re.search(r'\[([^]]+)\]', row['question']).group(1))
            d = retrieve(context[3], seed, warm_plans[row['id']]['plan'], context[4], context[1], context[2], 32000, mode, pack_capsules)
            run_reader('lexbeam', context[0], seed, warm_plans[row['id']]['plan'], d.allowed, row['question'], None)
    records, reference = [], {}
    audit_maps = ({eid: i for i, eid in enumerate(context[0].edges)},
                  {cid: i for i, cid in enumerate(sorted(context[4].capsules))})
    for i, row in enumerate(rows):
        modes = ['C', winner] if i % 2 == 0 else [winner, 'C']
        records.extend(run_pass([row], plans, modes, 0, context, args.output, reference, audit_maps))
        if (i + 1) % 100 == 0:
            event('paired_test_progress', completed=i + 1)
    summary = summarize(records)
    by = {(r['approach'], r['hop']): r for r in summary}
    for hop, value in ((0, .7315391473), (1, .8255306638), (2, .8005160996), (3, .5685706785)):
        assert abs(by['C', hop]['f1'] - value) < 1e-6, 'Paired C F1 regression'
    assert fingerprints(args.data) == lock['fingerprints'], 'Changed inputs during test'
    for mode, filename, label in ((winner, 'results.json', 'capsule_improved'),
                                  ('C', 'paired_control.json', 'capsule_current')):
        own_rows = [dict(r, approach=label) for r in records if r['approach'] == mode]
        own_summary = [dict(r, approach=label) for r in summary if r['approach'] == mode]
        own_protocol = dict(protocol, improved_variant=winner, selection_lock_sha256=lock['lock_sha256'],
            method='Predicted-plan partial-capsule evidence; B adds bounded frontier capsule bridging',
            timing='Current paired single-process warm timings; planner inference and answer LLM excluded',
            paired_control=str(args.output / 'paired_control.json'),
            regression_panel='Historically seen matched TEST300; no selection on test',
            ms_extension='Indexed BFS extensions of GraphRAG 3.3.0 LocalSearchMixedContext; no native hop switch')
        dump(args.output / filename, dict(protocol=own_protocol, summary=own_summary, rows=own_rows))
    dump(args.output / 'paired_deltas.json', bootstrap(records))
    dump(args.output / 'test_offline_build.json', context[-1].build_audit)
    write_report(args.output, lock)
    event('paired_test_complete', summary=summary)


def write_report(output, lock):
    summary = lock['dev_summary']
    lines = ['# Capsule path delivery: predeclared evaluation', '',
        'C keeps top-32 whole-capsule packing. P packs complete predicted paths from the identical pool. '
        'B adds bounded capsule postings at intermediate frontier nodes. P/B are partial-capsule methods '
        'and use the cached predicted plan during retrieval; Microsoft indexed BFS extensions remain plan-blind.', '',
        'All methods retain the exact entity, frozen LAYA cap-24 top-1 plan, 32,000-token ceiling and shared '
        'lexbeam reader. Planner inference and final answer LLM time are excluded. No gold labels enter routing.', '',
        'DEV uses the same 300 IDs per cell in three measured passes with rotating cell order. '
        'Timing entries are medians of the three pass-level percentiles. Evidence and prediction hashes '
        'agree on all 900 method/question pairs across repeats.', '',
        '| DEV cell | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | Total p50/p95 ms |',
        '|---|---:|---:|---:|---:|---:|---:|']
    by = {(r['approach'], r['hop']): r for r in summary}
    for mode in ('C', 'P', 'B'):
        r = by[mode, 0]
        lines.append(f"| {mode} | {by[mode, 1]['f1']:.5f} | {by[mode, 2]['f1']:.5f} | {by[mode, 3]['f1']:.5f} | {r['f1']:.5f} | {r['em']:.5f} | {r['total_ms_p50']:.2f}/{r['total_ms_p95']:.2f} |")
    selection = lock['selection']
    lines += ['', f"Frozen selection: **{selection['winner']}**. The predeclared acceptance requires 3-hop F1 ≥ .6500; "
        'overall F1/EM ≥ C; each short-hop F1 ≥ C − .005; zero guard/audit/reader violations; '
        'p50 ≤ 1.5×C; p95 ≤ min(2×C, 150 ms).', '']
    for mode, result in selection['acceptance'].items():
        failed = ', '.join(k for k, passed in result['checks'].items() if not passed) or 'none'
        lines.append(f"{mode}: {'PASS' if result['passed'] else 'FAIL'}; failed gates: {failed}.")
    lines += ['', f"Selection lock: `{output.relative_to(ROOT) / 'selection_lock.json'}`; SHA-256 `{lock['lock_sha256']}`. "
        'Code, ordered DEV IDs, KB, capsule build, token costs, both plan caches and decision rule were hashed before test answers were opened.', '',
        'Limits: three steps, 128 frontier nodes/layer, two witnesses/node, 40,000 matching edge/witness pairs '
        '(including rejected repeats), 32 initial + 32 additional capsules, 204,800 opened memberships, '
        '512 + 128 posting requests. Trips and no-complete-path/no-fit outcomes fall back to C; all attempted work is timed. '
        'Seed membership scans and supergraph pushes remain the unchanged exact-seed index implementation.', '']
    for mode in ('C', 'P', 'B'):
        r = by[mode, 0]
        lines.append(f"{mode}: retrieval p50/p95 {r['retrieval_ms_p50']:.2f}/{r['retrieval_ms_p95']:.2f} ms; "
            f"reader {r['reader_ms_p50']:.2f}/{r['reader_ms_p95']:.2f} ms; "
            f"hard trips {r['hard_trip_count']}; reader overflows {r['reader_overflow_count']}; "
            f"saturation events {r['extra_saturation_count']}; fallback counts across three passes {r['fallback_counts']}.")
    offline = json.loads((output / 'offline_build.json').read_text())
    lines += ['', f"Offline capsule-only buckets/postings: {offline['auxiliary_build_seconds']:.2f} s; "
        f"incremental process working set {offline['incremental_rss_bytes'] / 2**20:.1f} MiB; "
        f"process peak {offline['process_peak_rss_bytes'] / 2**20:.1f} MiB. "
        f"Validated {offline['capsules']:,} capsules / {offline['memberships']:,} memberships; "
        f"max capsule size {offline['max_capsule_edges']}; max seed memberships {offline['max_seed_memberships']}; "
        f"max supergraph degree {offline['max_supergraph_degree']}. "
        'The memory delta includes retained buckets/postings and allocator effects; it is not a serialized index size.', '',
        'Each delivered edge was audited against its named admitted capsule and the 32k cost recomputation. '
        'First-pass compact edge/capsule provenance is saved in `evidence_audit.jsonl`; all passes retain '
        'evidence/prediction hashes and work counters. Candidate/node audit unions are outside every timer. '
        'The offline represented-fact diagnostic is never used for routing or reported as budget-compliant accuracy.', '']
    if (output / 'results.json').exists():
        improved = json.loads((output / 'results.json').read_text())
        control = json.loads((output / 'paired_control.json').read_text())
        lines += ['| Locked TEST regression panel | Hop | F1 | EM | Total p50/p95 ms |', '|---|---:|---:|---:|---:|']
        for dataset, label in ((control, 'Paired C'), (improved, 'Selected ' + selection['winner'])):
            for r in dataset['summary']:
                lines.append(f"| {label} | {r['hop']} | {r['f1']:.5f} | {r['em']:.5f} | {r['total_ms_p50']:.2f}/{r['total_ms_p95']:.2f} |")
        lines += ['', 'The panel has been historically seen; this is a locked regression comparison. '
            'The paired C F1 matches the frozen baseline within 1e-6. Paired bootstrap intervals are in '
            '`paired_deltas.json` (10,000 draws stratified within hops). No reselection follows test.', '']
        imp = {r['hop']: r for r in improved['summary']}
        ctl = {r['hop']: r for r in control['summary']}
        target_pass = imp[3]['f1'] >= .65
        short_pass = all(imp[h]['f1'] >= ctl[h]['f1'] - .005 for h in (1, 2))
        lines += [f"TEST three-hop F1 target .6500: {'PASS' if target_pass else 'FAIL'}. "
                  f"Short-hop preservation within .005: {'PASS' if short_pass else 'FAIL'}.", '']
    else:
        lines += ['Neither variant is eligible for a new test sweep. C is retained; experimental P/B scores above '
                  'are DEV only. No improved TEST results are claimed.', '']
    lines += ['Microsoft comparison rows belong to the complete matched indexed BFS extensions of GraphRAG '
        '3.3.0 LocalSearchMixedContext (no native hop switch). Incomplete stock/unindexed timings and '
        'unbudgeted diagnostic unions must remain separate.', '']
    text = '\n'.join(lines)
    (ROOT / 'docs/capsule_size_ablation/capsule_paths_results.md').write_text(text, encoding='utf8')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--stage', required=True, choices=('dev', 'freeze', 'test'))
    parser.add_argument('--data', type=Path, default=DATA)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--lock', type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    allowed = (ROOT / 'artifacts/cache/capsule_paths').resolve()
    if not args.output.is_relative_to(allowed) or args.output == allowed:
        raise ValueError('Output must be a fresh run below artifacts/cache/capsule_paths')
    if os.environ.get('PYTHONHASHSEED') != '0':
        raise ValueError('Set PYTHONHASHSEED=0 for timed evaluation')
    {'dev': stage_dev, 'freeze': stage_freeze, 'test': stage_test}[args.stage](args)


if __name__ == '__main__':
    main()
