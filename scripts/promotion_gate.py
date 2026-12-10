"""Promotion gate for the capsule-size study.

Reads aggregate.json + builds.json (dev split, seed 42 ONLY), ranks all
variants by dev top8 F1, and promotes the 3 highest-scoring variants that are
not the two locked baselines (docs/capsule_generation_findings.md):
  - reference
  - radius3_boundary30   (current recommended production setting)

Decision report only: writes promotion_report.json. No test evaluation, no
branch commits of research data. Run after scripts/capsule_size_study.py
--reaggregate (or scripts/aggregate.py directly).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDY_DIR_DEFAULT = ROOT / 'artifacts/cache/capsule_size_study'

BASELINES = ('reference', 'radius3_boundary30')


def combo(records, variant, seed, split, budget, rank):
    for r in records:
        if (r['variant'] == variant and r['seed'] == seed and r['split'] == split
                and r['budget'] == budget and r['rank'] == rank):
            return r.get('scalars', {})
    return {}


def run_gate(study_dir, out_dir=None):
    study_dir = Path(study_dir)
    out_dir = Path(out_dir or study_dir)
    records = json.loads((out_dir / 'aggregate.json').read_text(encoding='utf8'))
    builds = json.loads((out_dir / 'builds.json').read_text(encoding='utf8'))
    dev = [r for r in records if r['split'] == 'dev' and r['seed'] == 42]
    variants = sorted({r['variant'] for r in dev})
    if not variants:
        raise SystemExit('no dev seed-42 rows in aggregate.json; run --reaggregate first')

    def get(v, budget, key):
        return combo(dev, v, 42, 'dev', budget, 'index').get(key)

    rows = []
    for v in variants:
        rows.append(dict(
            variant=v,
            dev_top8_f1=get(v, 'top8', 'f1'),
            dev_edge1000_f1=get(v, 'edge1000', 'f1'),
            dev_top8_p50_ms=get(v, 'top8', 'query_p50_ms'),
            dev_top8_p95_ms=get(v, 'top8', 'query_p95_ms'),
            dev_top8_selected_edges=get(v, 'top8', 'selected_edges'),
        ))
    rows.sort(key=lambda r: (-(r['dev_top8_f1'] or 0.0), r['variant']))
    for rank, r in enumerate(rows):
        r['delta_vs_reference_top8'] = (round(r['dev_top8_f1'] - get('reference', 'top8', 'f1'), 6)
                                        if r['dev_top8_f1'] is not None and get('reference', 'top8', 'f1') is not None
                                        else None)
        r['delta_vs_radius3_top8'] = (round(r['dev_top8_f1'] - get('radius3_boundary30', 'top8', 'f1'), 6)
                                      if r['dev_top8_f1'] is not None and get('radius3_boundary30', 'top8', 'f1') is not None
                                      else None)
        r['rank'] = rank + 1

    eligible = [r for r in rows if r['variant'] not in BASELINES
                and r['dev_top8_f1'] is not None]
    candidates = [r['variant'] for r in eligible[:3]]
    cand_set = set(candidates)
    for r in rows:
        r['is_candidate'] = r['variant'] in cand_set

    report = {
        'rule': ('Promote to the locked test sweep the 3 variants with the highest dev seed-42 '
                 'top8 F1 that are NOT the two locked baselines (reference, radius3_boundary30 '
                 'from docs/capsule_generation_findings.md, where radius3_boundary30 is the '
                 'current recommended production setting). Dev evidence only (seed 42): each '
                 'row carries dev top8/edge1000 F1, dev top8 query p50/p95 ms and selected edges, '
                 'plus deltas of dev top8 F1 vs both baselines. Latency values are descriptive '
                 'under concurrent laptop load; the sweep does not retune on test.'),
        'baselines': list(BASELINES),
        'ranking': rows,
        'candidates': candidates,
        'builds_manifests': len(builds),
        'note': ('Next step: test sweep (seeds 42 43 44) via '
                 'scripts/capsule_size_study.py --test <v1> <v2> <v3> in the laya worktree; '
                 'do not retune on test.'),
    }
    path = out_dir / 'promotion_report.json'
    path.write_text(json.dumps(report, indent=2), encoding='utf8')
    return report


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--study-dir', type=Path, default=STUDY_DIR_DEFAULT)
    ap.add_argument('--output', type=Path, default=None, help='Output dir (default: study dir)')
    args = ap.parse_args()
    report = run_gate(args.study_dir, args.output)
    print(json.dumps(dict(event='promotion_gate', candidates=report['candidates'],
                          top3=[r['variant'] for r in report['ranking'][:3]])), flush=True)


if __name__ == '__main__':
    main()
