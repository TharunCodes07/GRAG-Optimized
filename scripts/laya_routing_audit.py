"""Audit LAYA's routing: is the accuracy loss DELIVERY or READING?

Decomposes the frozen-LAYA reader's per-question loss for each approach into:
  - delivery_gap : gold answer / gold path facts were NOT in the delivered
    context (capsule too small, or search missed it) - not LAYA's fault.
  - reading_gap  : the gold path WAS fully readable from the delivered facts,
    but LAYA's own plan still failed to reach the answer - LAYA's routing fault.
  - laya_bonus   : gold path NOT fully readable, yet LAYA still reached it.
This isolates "is the LAYA router doing a bad job?" from "is the capsule too
small to carry the facts?" and points the next size/technique sweep at the right
axis. Pure stdlib JSON - no model, no GPU, no API.
"""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METRICS = ROOT / 'artifacts/cache/microsoft_graphrag/comparison_metrics.json'
SAMPLES = ROOT / 'artifacts/cache/microsoft_graphrag/samples.json'
PLANS = ROOT / 'artifacts/cache/capsule_generation/plans.json'
OUT = ROOT / 'artifacts/cache/microsoft_graphrag/laya_routing_audit.json'

FOCUS = 'capsule_radius3_boundary30'


def main():
    data = json.loads(METRICS.read_text(encoding='utf8'))
    samples = {s['id']: s for s in json.loads(SAMPLES.read_text(encoding='utf8'))}
    plans = json.loads(PLANS.read_text(encoding='utf8'))['rows']

    def classify(row, approach):
        """One question's loss category for a given approach row."""
        # Only the capsule approaches carry a frozen LAYA reader over their own
        # delivered facts; MS rows use the same reader but a different context.
        solved = row['reader_em'] == 1.0
        gold_readable = row['complete_explicit_path'] == 1.0
        if solved and gold_readable:
            return 'solved'                      # LAYA got it, gold path was there
        if solved and not gold_readable:
            return 'laya_bonus'                  # LAYA found a way the gold path diagnostic missed
        if not solved and gold_readable:
            return 'reading_gap'                  # facts delivered, LAYA's plan still failed
        return 'delivery_gap'                     # gold path not readable from delivered facts

    # ---- overall per approach
    by_app = defaultdict(lambda: defaultdict(int))
    for row in data['rows']:
        by_app[row['approach']][classify(row, row['approach'])] += 1
    print('=== Loss decomposition (reader EM, frozen LAYA reader) ===')
    print(f'{"approach":26s} {"n":>4} {"solved":>7} {"laya_bonus":>10} {"reading_gap":>11} {"delivery_gap":>12}   (reading_gap / (reading_gap+delivery_gap) = LAYA-attributable share of misses)')
    decomposition = {}
    for app in ('microsoft_standard', 'microsoft_anchor', 'capsule_reference',
                'capsule_label_propagation', 'capsule_radius3_boundary30'):
        c = by_app[app]
        n = sum(c.values())
        misses = c['reading_gap'] + c['delivery_gap']
        laya_share = (c['reading_gap'] / misses) if misses else float('nan')
        print(f'{app:26s} {n:4d} {c["solved"]:7d} {c["laya_bonus"]:10d} {c["reading_gap"]:11d} {c["delivery_gap"]:12d}   LAYA share of misses = {laya_share*100:.0f}%')
        decomposition[app] = dict(n=n, solved=c['solved'], laya_bonus=c['laya_bonus'],
                                 reading_gap=c['reading_gap'], delivery_gap=c['delivery_gap'],
                                 laya_attributable_share=laya_share)

    # ---- per-hop for the focus approach
    print(f'\n=== Per-hop, {FOCUS} ===')
    by_hop = defaultdict(lambda: defaultdict(int))
    for row in data['rows']:
        if row['approach'] != FOCUS:
            continue
        by_hop[row['hop']][classify(row, FOCUS)] += 1
    hop_table = {}
    for hop in (1, 2, 3):
        c = by_hop[hop]
        n = sum(c.values())
        print(f'hop {hop}: n={n} solved={c["solved"]} laya_bonus={c["laya_bonus"]} reading_gap={c["reading_gap"]} delivery_gap={c["delivery_gap"]}')
        hop_table[hop] = dict(n=n, **c)

    # ---- LAYA plan vs gold path on the READING-GAP questions (focus approach)
    # reading_gap = facts delivered, LAYA still failed. Inspect plan divergence.
    gap_rows = [r for r in data['rows']
                if r['approach'] == FOCUS and classify(r, FOCUS) == 'reading_gap']
    plan_stats = defaultdict(list)
    divergence = defaultdict(int)
    examples = []
    no_plan = 0
    for r in gap_rows:
        s = samples[r['id']]
        p = plans.get(r['id'])
        lapa = p.get('plan', []) if p else None
        gold = s['scoring_only_plan'] or []
        if lapa is None:
            no_plan += 1
            divergence['no_laya_plan_row'] += 1
            if len(examples) < 6:
                examples.append(dict(id=r['id'], hop=r['hop'], question=s['question'],
                                     gold_path=gold, laya_plan=None, laya_confidence=None,
                                     note='no cached LAYA plan row for this id'))
            continue
        lapa_sig = json.dumps(lapa)
        gold_sig = json.dumps(gold)
        plan_stats['laya_len'].append(len(lapa))
        plan_stats['gold_len'].append(len(gold))
        if lapa_sig == gold_sig:
            divergence['same_plan_but_failed'] += 1
        elif lapa == []:
            divergence['laya_abstained_empty'] += 1
        else:
            divergence['different_plan'] += 1
        if len(examples) < 6:
            examples.append(dict(id=r['id'], hop=r['hop'], question=s['question'],
                                 gold_path=gold, laya_plan=lapa, laya_confidence=plans.get(r['id'], {}).get('confidence')))
    print('\n=== LAYA plan divergence on reading_gap questions (%d total) ===' % len(gap_rows))
    for k in ('same_plan_but_failed', 'laya_abstained_empty', 'different_plan'):
        print(f'  {k:24s}: {divergence.get(k,0)}')
    if plan_stats['laya_len']:
        import statistics as st
        print(f'  plan length  LAYA mean {st.mean(plan_stats["laya_len"]):.1f} vs gold mean {st.mean(plan_stats["gold_len"]):.1f}')
    print('  examples (question | gold path -> LAYA plan):')
    for e in examples:
        print(f'    [{e["id"]}] {e["question"][:70]!r}')
        print(f'       gold={e["gold_path"]}  LAYA={e["laya_plan"]} (conf {e["laya_confidence"]})')

    OUT.write_text(json.dumps(dict(decomposition=decomposition, focus_per_hop=hop_table,
                                   reading_gap_examples=examples, reading_gap_divergence=dict(divergence)),
                               indent=1, default=str), encoding='utf8')
    print(f'\nwrote {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
