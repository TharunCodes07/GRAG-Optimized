"""Independent persisted-result audit; never reroutes or reselects on test."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import pickle

from benchmark_capsule_paths import (
    BUILD, DATA, ROOT, fingerprints, object_sha, sha, validate_lock,
)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--run', type=Path, default=ROOT/'artifacts/cache/capsule_paths/astra_paths_v2')
    args = parser.parse_args()
    path = args.run
    lock = json.loads((path/'selection_lock.json').read_text())
    validate_lock(lock, fingerprints(DATA), sha(path/'dev_results.json'))
    assert lock['selection']['winner'] == 'B'
    assert (path/'selection_lock.json').stat().st_mtime <= (path/'test_started.json').stat().st_mtime
    improved = json.loads((path/'results.json').read_text())
    control = json.loads((path/'paired_control.json').read_text())
    baseline = json.loads((ROOT/'artifacts/cache/hop_depth_final/results.json').read_text())
    expected = {r['id']: r for r in baseline['rows'] if r['approach'] == 'capsule_current'}
    by_id = {r['id']: r for r in improved['rows']}
    assert len(by_id) == len(improved['rows']) == len(expected) == 300
    assert by_id.keys() == expected.keys()
    assert {r['id'] for r in control['rows']} == expected.keys()
    assert improved['protocol']['selection_lock_sha256'] == lock['lock_sha256']
    for r in control['rows']:
        assert abs(r['f1']-expected[r['id']]['f1']) < 1e-12
        assert r['em'] == expected[r['id']]['em']
    for r in by_id.values():
        assert r['hop'] == expected[r['id']]['hop']
        assert r['approach'] == 'capsule_improved'
        assert r['context_tokens'] <= 32000 and r['hard_trip'] is None
        assert not r['overflow'] and r['budget_violations'] == r['provenance_violations'] == 0
        assert r['extra_capsules'] <= 32 and r['admitted_capsules'] <= 64
        assert r['opened_memberships'] <= 204800 and r['inspected_pairs'] <= 40000
        assert r['posting_requests_step2'] <= 512 and r['posting_requests_step3'] <= 128
        assert max(r['widths']) <= 128
    # Recheck every delivered edge against the independently loaded frozen build,
    # rather than trusting the driver's zero-violation summary counters.
    import pandas as pd
    edge_ids = pd.read_parquet(ROOT/'artifacts/cache/microsoft_graphrag/relationships.parquet')['id'].tolist()
    costs = json.loads((ROOT/'artifacts/cache/microsoft_graphrag/fact_tokens.json').read_text())
    with BUILD.open('rb') as handle:
        build = pickle.load(handle)
    caps = {c.id: c for c in build.capsules}
    cap_ids = sorted(caps)
    seen, facts_checked = set(), 0
    with (path/'evidence_audit.jsonl').open() as handle:
        for line in handle:
            audit = json.loads(line)
            if audit['mode'] != 'B' or audit['id'] not in by_id:
                continue
            qid = audit['id']
            assert qid not in seen
            seen.add(qid)
            row = by_id[qid]
            facts = audit['facts']
            positions = [p for p, _ in facts]
            assert len(set(positions)) == len(facts) == row['selected_facts']
            assert object_sha(facts) == row['evidence_sha256']
            assert costs['header_tokens'] + sum(costs['counts'][i] for i in positions) == row['context_tokens']
            admitted = set(audit['admitted'])
            assert len(admitted) == row['admitted_capsules'] <=64
            for edge_position, cap_position in facts:
                cid = cap_ids[cap_position]
                assert cid in admitted and edge_ids[edge_position] in caps[cid].edge_ids
                facts_checked += 1
    assert seen == by_id.keys()
    result = dict(passed=True, queries=len(seen), delivered_edge_provenances_checked=facts_checked,
        all_input_and_code_fingerprints_match=True, control_predictions_match=True,
        lock_precedes_test=True, token_costs_recomputed=True,
        max_context_tokens=max(r['context_tokens'] for r in by_id.values()),
        max_admitted_capsules=max(r['admitted_capsules'] for r in by_id.values()),
        max_inspected_pairs=max(r['inspected_pairs'] for r in by_id.values()))
    (path/'parent_verification.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
