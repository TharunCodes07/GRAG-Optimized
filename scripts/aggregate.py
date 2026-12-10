"""Standalone re-aggregation for the capsule-size study JSONLs.

Recomputes the same aggregation math as scripts/capsule_size_study.py:
aggregate_records over the already-written dev_*_screen.jsonl / *_test.jsonl
files, WITHOUT rebuilding graphs, plans, evaluation or protocol.
Pure CPU: stdlib + numpy only. Do not import the study module here.

Output shapes (also produced by the study script's main() tail, so future
full runs stay byte-compatible):
  aggregate.json: one flat record per (variant, seed, split, budget, rank),
    carrying variant/seed/split/budget/rank plus a nested "scalars" dict
    (combo metrics) and nested "support" / "hop_f1" dicts -- no cross-combo
    key collision (the old flat re-copy collided on shared scalar names).
  builds.json: one entry per build_<variant>_<seed>.json manifest.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
STUDY_DIR_DEFAULT = ROOT / 'artifacts/cache/capsule_size_study'


def percentile(values, p):
    values = sorted(values)
    if not values:
        return None
    k = (len(values) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    frac = k - lo
    return values[lo] * (1 - frac) + values[hi] * frac


def aggregate_records(records, variant, seed, split):
    """Same math as capsule_size_study.aggregate_records: per-(budget,rank)
    tuple keys + string keys for per-hop F1 and annotated-support metrics."""
    rows = [r for r in records if not r.get('scoring_only')]
    by = {}
    for mode in set(r['budget'] for r in rows):
        for rank in set(r['rank'] for r in rows if r['budget'] == mode):
            sub = [r for r in rows if r['budget'] == mode and r['rank'] == rank]
            rec = dict(variant=variant, split=split, seed=seed, budget=mode, rank=rank,
                       n=len(sub),
                       f1=float(np.mean([r['f1'] for r in sub])),
                       em=float(np.mean([r['em'] for r in sub])),
                       recall=float(np.mean([r['recall'] for r in sub])),
                       selected_edges=float(np.mean([r['selected_edges'] for r in sub])),
                       query_mean_ms=float(np.mean([r['query_ms'] for r in sub])),
                       query_p50_ms=percentile([r['query_ms'] for r in sub], 50),
                       query_p95_ms=percentile([r['query_ms'] for r in sub], 95),
                       planner_p50_ms=percentile([r['fixed_planner_ms'] for r in sub], 50),
                       abstained=float(np.mean([r['abstained'] for r in sub])),
                       truncated=float(np.mean([r['truncated'] for r in sub])))
            if sub[0].get('context_tokens') is not None:
                rec['context_tokens_mean'] = float(np.mean([r['context_tokens'] for r in sub]))
                rec['context_tokens_p95'] = percentile([r['context_tokens'] for r in sub], 95)
            by[(mode, rank)] = rec
    # per-hop f1 for base budgets, index rank (3-hop weakness tracking)
    hop_f1 = {}
    for hop in (1, 2, 3):
        for mode in ('top8', 'edge1000'):
            sub = [r for r in rows if r['hop'] == hop and r['budget'] == mode and r['rank'] == 'index']
            if sub:
                hop_f1[f'{mode}_hop{hop}_index'] = float(np.mean([r['f1'] for r in sub]))
                hop_f1[f'{mode}_hop{hop}_plan_aware'] = float(np.mean([
                    r['f1'] for r in rows if r['hop'] == hop and r['budget'] == mode and r['rank'] == 'plan_aware']))
    supp = [r for r in records if r.get('scoring_only')]
    supp_extra = {}
    if supp:
        for mode in ('top8', 'edge1000'):
            sub = [r for r in supp if r['budget'] == mode]
            if sub:
                supp_extra[f'annotated_support_recall_{mode}'] = float(np.mean([r['annotated_support_recall'] for r in sub]))
                supp_extra[f'annotated_complete_support_{mode}'] = float(np.mean([r['annotated_complete_support'] for r in sub]))
    out = {}
    for (mode, rank), v in sorted(by.items()):
        out[(mode, rank)] = v
    out.update(hop_f1)
    out.update(supp_extra)
    return out


# Top-level *.jsonl evaluation files: dev_*_<seed>_screen.jsonl today,
# test_*_<seed>_test.jsonl and test_*_<seed>_token12000.jsonl after a test
# sweep. Grouping is by record fields (variant, seed, split), not filename.
_BUILD_MANIFEST_RE = re.compile(r'^build_(.+)_(\d+)\.json$')
_BUILD_FIELDS = ('seconds', 'capsules', 'edge_coverage', 'edge_duplication',
                 'node_memberships', 'pickle_bytes', 'provenance', 'reused_from')


def load_groups(study_dir):
    groups = {}
    for path in sorted(Path(study_dir).glob('*.jsonl')):
        with path.open(encoding='utf8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                groups.setdefault((r['variant'], r['seed'], r['split']), []).append(r)
    return groups


def build_records(agg, variant, split, seed):
    """One flat, non-colliding record per (budget, rank) combo.

    Group-level scalars (per-hop f1, annotated support) are nested, so they
    are repeated verbatim on every combo record but never collide with
    per-combo metric names."""
    hop_f1 = {k: v for k, v in agg.items()
              if isinstance(k, str) and re.fullmatch(r'.*_hop[123]_(index|plan_aware)', k)}
    support = {k: v for k, v in agg.items() if isinstance(k, str) and k.startswith('annotated_')}
    records = []
    for key in sorted(k for k in agg if isinstance(k, tuple)):
        records.append(dict(variant=variant, split=split, seed=seed,
                            budget=key[0], rank=key[1],
                            scalars=dict(agg[key]),
                            hop_f1=dict(hop_f1),
                            support=dict(support)))
    return records


def load_builds(study_dir):
    entries = []
    for path in sorted(Path(study_dir).glob('build_*.json')):
        m = _BUILD_MANIFEST_RE.match(path.name)
        if not m:
            continue
        meta = json.loads(path.read_text(encoding='utf8'))
        entry = dict(name=m.group(1), seed=int(m.group(2)))
        for k in _BUILD_FIELDS:
            entry[k] = meta.get(k)
        entries.append(entry)
    entries.sort(key=lambda e: (e['name'], e['seed']))
    return entries


def run_aggregation(study_dir, out_dir=None):
    study_dir = Path(study_dir)
    out_dir = Path(out_dir or study_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    final_records = []
    for (variant, seed, split), records in sorted(load_groups(study_dir).items()):
        agg = aggregate_records(records, variant, seed, split)
        final_records.extend(build_records(agg, variant, split, seed))
    (out_dir / 'aggregate.json').write_text(json.dumps(final_records, indent=2), encoding='utf8')
    builds = load_builds(study_dir)
    (out_dir / 'builds.json').write_text(json.dumps(builds, indent=2), encoding='utf8')
    return len(final_records), len(builds)


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--study-dir', type=Path, default=STUDY_DIR_DEFAULT)
    ap.add_argument('--output', type=Path, default=None,
                   help='Output dir (default: the study dir)')
    args = ap.parse_args()
    records, builds = run_aggregation(args.study_dir, args.output)
    print(json.dumps(dict(event='reaggregated', records=records, builds=builds)), flush=True)


if __name__ == '__main__':
    main()
