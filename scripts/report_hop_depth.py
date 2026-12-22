"""Render the matched hop-depth benchmark and optional improved capsule rows."""
from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LABELS = {'ms_bfs_h1': 'MS + BFS 1 hop', 'ms_bfs_h2': 'MS + BFS 2 hops', 'ms_bfs_h3': 'MS + BFS 3 hops', 'capsule_current': 'Capsule current', 'capsule_improved': 'Capsule paths'}


def render(results, out):
    summaries = results['summary']
    totals = [r for r in summaries if r['hop'] == 0]
    order = [k for k in LABELS if any(r['approach'] == k for r in totals)]
    order += [r['approach'] for r in totals if r['approach'] not in order]
    by = {(r['approach'], r['hop']): r for r in summaries}
    labels = dict(LABELS)
    if results.get('paired_control_summary'):
        labels['capsule_current'] = 'Capsule previous (paired)'
    name = lambda k: labels.get(k, k)
    lines = ['# Matched MetaQA search-depth comparison', '',
        '300 identical test questions, 100 per question hop. Answer-set F1 and exact match use the same frozen LAYA plans and lexbeam reader. All methods have a 32,000-token ceiling. These are retrieval-plus-shared-reader scores and timings; planner inference and final LLM answer generation are excluded.', '',
        '**Microsoft rows are experimental BFS extensions of GraphRAG 3.3.0 local search with equivalent indexed assembly. Microsoft has no native 1/2/3-hop switch.** Exact entity linking is shared with capsules. Incomplete unmodified/native timing diagnostics are excluded.', '',
        '| Method | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | p50 ms | p95 ms |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k in order:
        r = by[k, 0]
        lines.append('| ' + name(k) + ' | ' + ' | '.join(f"{by[k,h]['f1']*100:.2f}%" for h in (1,2,3)) + f" | {r['f1']*100:.2f}% | {r['em']*100:.2f}% | {r['total_ms_p50']:.2f} | {r['total_ms_p95']:.2f} |")
    if 'capsule_improved' in order:
        lines += ['', 'Capsule paths uses predicted-plan-guided **partial-capsule evidence** packing; selected variant B adds bounded frontier capsule lookups. The Microsoft BFS retrievers are plan-blind; all readers receive the same frozen predicted plan. This changes the retrieval/delivery policy. See the development selection and locked-test report in [capsule_paths_results.md](capsule_paths_results.md).']
        paired = results.get('paired_control_summary')
        if paired:
            r = next(r for r in paired if r['hop'] == 0)
            earlier = next(r for r in results['matrix_control_summary'] if r['hop'] == 0)
            lines += ['', f"The two capsule rows use the paired test run, with control total p50/p95 {r['total_ms_p50']:.2f}/{r['total_ms_p95']:.2f} ms and unchanged control F1. The earlier standalone fixed-depth matrix control timing ({earlier['total_ms_p50']:.2f}/{earlier['total_ms_p95']:.2f} ms) remains archived; use the paired rows for before/after timing."]
    lines += ['', '## Latency by question type', '', '| Method | 1-hop p50 ms | 2-hop p50 ms | 3-hop p50 ms |', '|---|---:|---:|---:|']
    for k in order:
        lines.append('| ' + name(k) + ' | ' + ' | '.join(f"{by[k,h]['total_ms_p50']:.2f}" for h in (1,2,3)) + ' |')
    lines += ['', '## Candidate growth and delivered evidence', '', '| Method | Mean candidate facts | Mean delivered facts | Mean context tokens |', '|---|---:|---:|---:|']
    for k in order:
        r = by[k,0]
        candidates = r.get('candidate_facts_mean')
        candidate_text = f'{candidates:.0f}' if candidates is not None else 'n/a'
        lines.append(f"| {name(k)} | {candidate_text} | {r['selected_facts']:.0f} | {r['context_tokens']:.0f} |")
    rows = results['rows']
    paired = {k: {r['id']: r for r in rows if r['approach'] == k and r['hop'] == 3} for k in order}
    comparisons = []
    rng = np.random.default_rng(6122617)
    for target in [k for k in order if k.startswith('capsule')]:
        reference = 'capsule_current' if target != 'capsule_current' else 'ms_bfs_h3'
        ids = sorted(set(paired[target]) & set(paired[reference]))
        if not ids:
            continue
        diff = np.array([paired[target][i]['f1'] - paired[reference][i]['f1'] for i in ids])
        means = diff[rng.integers(0, len(ids), size=(5000, len(ids)))].mean(axis=1)
        lo, hi = np.percentile(means, [2.5, 97.5]) * 100
        comparisons.append(dict(target=target, reference=reference, delta_pts=float(diff.mean()*100), ci95_pts=[float(lo), float(hi)], n=len(ids)))
    lines += ['', 'Paired question bootstrap (5,000 resamples, 3-hop F1 difference, descriptive 95% interval):', '']
    for c in comparisons:
        lines.append(f"- {name(c['target'])} vs {name(c['reference'])}: {c['delta_pts']:+.2f} points [{c['ci95_pts'][0]:+.2f}, {c['ci95_pts'][1]:+.2f}], n={c['n']}.")
    lines += ['', 'The current capsule control reproduces the historical 73.1539% overall / 56.8571% 3-hop F1 on the current sample. These test questions have appeared in earlier campaigns and are a regression panel, not a new untouched holdout. New settings must be selected on development data.', '',
        'Breadth expands candidate reach, while finite context packing can discard required intermediate edges. Candidate counts are distinct graph facts in the candidate pool; capsule counts are the union of the routed capsule pool. They are not traversal-operation counts. Larger search depth does not guarantee monotonic accuracy or latency.', '',
        'Protocol: [hop_depth_protocol.md](hop_depth_protocol.md). Final timing-audited query records, protocol, hashes, and summaries: `artifacts/cache/hop_depth_final/`. The earlier indexed run is retained separately. Improvements, if present, retain separate provenance and development selection records.', '']
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix('.md').write_text('\n'.join(lines), encoding='utf8')
    out.with_suffix('.json').write_text(json.dumps(dict(summary=summaries, comparisons=comparisons, paired_control_summary=results.get('paired_control_summary'), matrix_control_summary=results.get('matrix_control_summary')), indent=2), encoding='utf8')
    legend = ''.join(f'<span><i style="background:var(--chart-{i+1})"></i>{html.escape(name(k))}</span>' for i,k in enumerate(order))
    table = ['<h2>Matched accuracy and latency</h2><p>Answer-set F1 and exact match, percent. 100 questions per hop; median and 95th percentile across all 300.</p><div class="table-wrap"><table><thead><tr><th>Method</th><th>1-hop</th><th>2-hop</th><th>3-hop</th><th>All F1</th><th>EM</th><th>p50 ms</th><th>p95 ms</th></tr></thead><tbody>']
    for k in order:
        r = by[k,0]
        cls = ' class="winner"' if k == 'capsule_improved' else ''
        table.append(f'<tr{cls}><td>{html.escape(name(k))}</td>' + ''.join(f'<td>{by[k,h]["f1"]*100:.1f}</td>' for h in (1,2,3)) + f'<td>{r["f1"]*100:.1f}</td><td>{r["em"]*100:.1f}</td><td>{r["total_ms_p50"]:.1f}</td><td>{r["total_ms_p95"]:.1f}</td></tr>')
    table.append('</tbody></table></div>')
    svg = ['<svg role="img" aria-label="Answer set F1 by question hop" viewBox="0 0 700 300">']
    for pct in (0,25,50,75,100):
        y = 250 - pct*2
        svg.append(f'<line x1="45" x2="690" y1="{y}" y2="{y}" class="grid"/><text x="35" y="{y+4}" text-anchor="end">{pct}</text>')
    width = min(36, 155/len(order))
    for h in (1,2,3):
        center = 145 + (h-1)*225
        for i,k in enumerate(order):
            value = by[k,h]['f1'] *100
            x = center - len(order)*width/2 + i*width
            y = 250-value*2
            svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{width-3:.1f}" height="{value*2:.1f}" fill="var(--chart-{i+1})"><title>{html.escape(name(k))}, {h}-hop: {value:.2f}%</title></rect>')
        svg.append(f'<text x="{center}" y="279" text-anchor="middle">{h}-hop questions</text>')
    svg.append('</svg>')
    latency = [f'<svg role="img" aria-label="Median and 95th percentile latency on log scale" viewBox="0 0 700 {65+len(order)*40}">']
    xmax = max(by[k,0]['total_ms_p95'] for k in order)
    maxpow = max(2, math.ceil(math.log10(xmax)))
    xpos = lambda ms: 175 + max(0, math.log10(max(ms,1)))/maxpow*410
    for power in range(maxpow+1):
        x = xpos(10**power)
        latency.append(f'<line x1="{x}" x2="{x}" y1="8" y2="{len(order)*40+12}" class="grid"/><text x="{x}" y="{len(order)*40+35}" text-anchor="middle">{10**power:g} ms</text>')
    for i,k in enumerate(order):
        y = 28+i*40
        a,b = by[k,0]['total_ms_p50'],by[k,0]['total_ms_p95']
        latency.append(f'<text x="160" y="{y+4}" text-anchor="end">{html.escape(name(k))}</text><line x1="{xpos(a)}" x2="{xpos(b)}" y1="{y}" y2="{y}" stroke="var(--chart-{i+1})" stroke-width="4"/><circle cx="{xpos(a)}" cy="{y}" r="6" fill="var(--chart-{i+1})"><title>p50 {a:.2f} ms; p95 {b:.2f} ms</title></circle><text x="{xpos(b)+8}" y="{y+4}">{a:.1f} / {b:.1f}</text>')
    latency.append('</svg>')
    method_note = ' Capsule paths uses predicted-plan partial-capsule packing and bounded frontier lookup; Microsoft BFS retrieval is plan-blind.' if 'capsule_improved' in order else ''
    document = '<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;color:var(--foreground);font-family:var(--font-sans)}h2{font-size:17px;margin:16px 0 8px}p{font-size:13px;color:var(--muted-foreground);line-height:1.5}svg{width:100%;display:block}svg text{font-size:12px;fill:var(--foreground);font-family:var(--font-sans)}.grid{stroke:var(--border);stroke-width:1}.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px}.legend span{display:flex;align-items:center;gap:5px}.legend i{width:10px;height:10px;display:inline-block;border-radius:2px}.table-wrap{overflow-x:auto}table{border-collapse:collapse;min-width:650px;width:100%;font-size:12px}th,td{padding:7px 5px;border-bottom:1px solid var(--border);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}.winner{font-weight:700}</style></head><body>'+''.join(table)+'<h2>Answer-set F1 by question hop</h2><div class="legend">'+legend+'</div>'+''.join(svg)+'<h2>Latency: median / 95th percentile</h2><p>Dots show p50; lines extend to p95. Logarithmic scale. Retrieval + shared reader; planner inference and answer LLM excluded.</p>'+''.join(latency)+'<p>Common 32k-token ceiling · Microsoft rows use explicit BFS extensions with equivalent indexed assembly.'+method_note+'</p></body></html>'
    out.with_suffix('.html').write_text(document, encoding='utf8')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--baseline', type=Path, default=ROOT/'artifacts/cache/hop_depth_final/results.json')
    parser.add_argument('--improved', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT/'docs/capsule_size_ablation/hop_depth_comparison')
    args = parser.parse_args()
    results = json.loads(args.baseline.read_text())
    if args.improved:
        improved = json.loads(args.improved.read_text())
        expected = {r['id']: r['hop'] for r in results['rows'] if r['approach'] == 'capsule_current'}
        assert len(improved['rows']) == len(expected) == 300
        assert {r['id']: r['hop'] for r in improved['rows']} == expected
        assert all(r['approach'] == 'capsule_improved' and r['context_tokens'] <= 32000 for r in improved['rows'])
        assert {(r['approach'], r['hop']) for r in improved['summary']} == {('capsule_improved', h) for h in (0,1,2,3)}
        paired_path = improved.get('protocol', {}).get('paired_control')
        if paired_path:
            paired = json.loads(Path(paired_path).read_text())
            baseline_f1 = {r['hop']: r['f1'] for r in results['summary'] if r['approach'] == 'capsule_current'}
            assert all(abs(r['f1'] - baseline_f1[r['hop']]) < 1e-8 for r in paired['summary'])
            results['paired_control_summary'] = paired['summary']
            results['matrix_control_summary'] = [r for r in results['summary'] if r['approach'] == 'capsule_current']
            results['summary'] = [r for r in results['summary'] if r['approach'] != 'capsule_current'] + paired['summary']
            results['rows'] = [r for r in results['rows'] if r['approach'] != 'capsule_current'] + paired['rows']
        results['summary'].extend(improved['summary'])
        results['rows'].extend(improved['rows'])
    render(results, args.output)


if __name__ == '__main__':
    main()
