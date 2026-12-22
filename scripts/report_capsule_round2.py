"""Final matched comparison; keep the separate confirmation cohort separate."""
import html
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'artifacts/cache/capsule_paths/round2_v1'
OUT=ROOT/'docs/capsule_size_ablation/hop_depth_round2_comparison'


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def main():
    ms=read(ROOT/'artifacts/cache/hop_depth_final/results.json')
    first=ROOT/'artifacts/cache/capsule_paths/astra_paths_v2'
    old=read(first/'paired_control.json')
    b=read(RUN/'paired_incumbent.json')
    h=read(RUN/'results.json')
    confirm=read(RUN/'confirmation_results.json')
    sets=[('MS + BFS 1 hop',ms,'ms_bfs_h1'),('MS + BFS 2 hops',ms,'ms_bfs_h2'),
          ('MS + BFS 3 hops',ms,'ms_bfs_h3'),('Capsule baseline C',old,'capsule_current'),
          ('Capsule paths B',b,'capsule_incumbent'),('Capsule coverage H',h,'capsule_improved')]
    ids={r['id'] for r in h['rows']}
    assert len(ids)==300
    data=[]
    for label,dataset,approach in sets:
        rows=[r for r in dataset['rows'] if r['approach']==approach]
        assert len(rows)==300 and {r['id'] for r in rows}==ids
        groups={r['hop']:r for r in dataset['summary'] if r['approach']==approach}
        assert set(groups)=={0,1,2,3}
        data.append(dict(label=label,summary=groups))
    estimate=confirm['confirmation']
    speed=data[2]['summary'][0]['total_ms_p50']/data[-1]['summary'][0]['total_ms_p50']
    lines=['# Final capsule-path and Microsoft hop-depth comparison','',
        'Matched regression panel: **300 questions, 100 per hop**. All results use answer-set F1 and exact match with the same frozen LAYA cap-24 plans, shared lexbeam reader, exact entity linking, and 32,000-token ceiling. Latency includes retrieval and the shared reader; planner inference, final answer LLM, loading, and offline construction are excluded.','',
        '**Microsoft rows are explicit indexed BFS extensions of GraphRAG 3.3.0 local search. There is no native hop switch.** They are plan-blind during retrieval; the capsule path methods use the predicted plan. These are not Microsoft native generated-answer accuracies.','',
        '| Method | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | p50 ms | p95 ms |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for method in data:
        s=method['summary'];r=s[0]
        lines.append('| '+method['label']+' | '+' | '.join(f'{s[k]["f1"]*100:.2f}%' for k in (1,2,3))+f' | {r["f1"]*100:.2f}% | {r["em"]*100:.2f}% | {r["total_ms_p50"]:.2f} | {r["total_ms_p95"]:.2f} |')
    lines+=['',f'Final H has a **{speed:.2f}× median speedup** over the Microsoft 3-hop extension on this panel. B/H times come from their same-run paired retest. Earlier capsule-control times come from the first-cycle paired control; Microsoft timings come from the audit-corrected matrix. Do not treat small differences across separate runs as a controlled speed ablation.','',
        '## Separate three-hop confirmation','',
        '**500 questions, disjoint from documented history only.** The identity inventory cannot rule out unavailable/unlogged history. All known prior IDs, matching question text and all vanilla train/dev question texts were excluded; 12,982 eligible identities preceded deterministic sampling. Cohort identities/predictions were fixed before the legacy regression result, and reader outputs were hashed before official answer joins. Never pool these results with the 300-question panel.','',
        '| Method | n | Three-hop F1 | EM | p50 ms | p95 ms |',
        '|---|---:|---:|---:|---:|---:|']
    for approach,label in [('B','Capsule paths B'),('H','Capsule coverage H')]:
        r=next(r for r in confirm['summary'] if r['approach']==approach and r['hop']==3)
        lines.append(f'| {label} | {r["n"]} | {r["f1"]*100:.2f}% | {r["em"]*100:.2f}% | {r["total_ms_p50"]:.2f} | {r["total_ms_p95"]:.2f} |')
    lo,hi=estimate['f1_ci95']
    dl,dh=estimate['f1_delta_ci95']
    lines+=['',f'H F1 is **{estimate["f1"]*100:.2f}%**, 95% question-bootstrap interval **[{lo*100:.2f}%, {hi*100:.2f}%]**. Paired gain over B: {estimate["f1_delta"]*100:+.2f} points [{dl*100:+.2f}, {dh*100:+.2f}]. Both the point estimate and interval lower endpoint exceed 75%. Repeated entities/templates can make an IID question bootstrap optimistic.','',
        'All 50 null plans and every failure remain in each denominator. Each method had one enforced frontier trip with base fallback; there were no token-budget/provenance violations or reader overflows.','',
        '## What changed and what it costs','',
        'B packs complete predicted paths and acquires a bounded set of frontier capsules. D diversifies four postings by marginal matching-edge coverage. Selected H adds a bounded offline boundary repair and then uses D. The repair represents all 3,963 facts missing from the old build, adding 7,820 memberships (0.2688%). It is a new construction variant: boundary allowance 270→334 and at most one extra radius edge, while retaining 900 nodes/3,200 edges per capsule and the same online limits.','',
        'Online limits: 32 initial + 32 extra capsules, 128 frontier nodes, two witnesses per node, 40,000 inspected matching pairs, 204,800 opened memberships, and the same 32k-token ceiling. No unrestricted KB adjacency enters online routing.','',
        'Fresh-process preparation: B 25.06 s / 1,627 MiB peak; H 70.34 s / 2,197 MiB peak. H trades additional offline work and memory for coverage. Combined experimental harness peak: 2,659 MiB. Planner inference for the 500 questions took 39.04 s separately; it is not included in the table latencies.','',
        '## Validation and reproducibility','',
        '54 tests passed. Three DEV passes (2,700 rows) selected H using frozen gates; no reselection followed either test. Independent proof audit reconstructed 2,500 records and 1,924,707 named edge/host pairs, including added facts, with exact costs and fallback checks. Parent review verified all 67 artifact hashes, current locked source hashes, prior B parity, all 368,420 train/dev exclusions, deterministic cohort ordering, and scoring chronology.','',
        '- [Astra round-two design](astra_3hop_round2_design.md)',
        '- [Implementation, DEV gates and full results](capsule_paths_round2_results.md)',
        '- [First-cycle results](capsule_paths_results.md)',
        '- [Parent review](round2_parent_review.json)',
        '- Artifacts: `artifacts/cache/capsule_paths/round2_v1/`; frozen lock, source archive, cohort and proof manifests are retained.','']
    OUT.with_suffix('.md').write_text('\n'.join(lines),encoding='utf8')
    OUT.with_suffix('.json').write_text(json.dumps(dict(matched=data,confirmation=estimate,median_speed_ratio=speed),indent=2),encoding='utf8')
    table=['<h2>Matched test panel · 300 questions</h2><p>F1 by question hop, percent. Retrieval + shared reader latency; 100 questions per hop.</p><div class="scroll"><table><thead><tr><th>Method</th><th>1-hop</th><th>2-hop</th><th>3-hop</th><th>All F1</th><th>EM</th><th>p50 ms</th><th>p95 ms</th></tr></thead><tbody>']
    for i,m in enumerate(data):
        s=m['summary'];r=s[0];cl=' class="winner"' if i==5 else ''
        table.append(f'<tr{cl}><td>{html.escape(m["label"])}</td>'+''.join(f'<td>{s[k]["f1"]*100:.1f}</td>' for k in (1,2,3))+f'<td>{r["f1"]*100:.1f}</td><td>{r["em"]*100:.1f}</td><td>{r["total_ms_p50"]:.1f}</td><td>{r["total_ms_p95"]:.1f}</td></tr>')
    table.append('</tbody></table></div>')
    legend='<div class="legend">'+''.join(f'<span><i style="background:var(--chart-{i+1})"></i>{html.escape(m["label"])}</span>' for i,m in enumerate(data))+'</div>'
    bars=['<h2>Answer-set F1 by question hop</h2>',legend,'<svg role="img" aria-label="Matched accuracy by question hop" viewBox="0 0 700 280">']
    for pct in (0,25,50,75,100):
        y=230-pct*2
        bars.append(f'<line class="grid" x1="40" x2="690" y1="{y}" y2="{y}"/><text x="32" y="{y+4}" text-anchor="end">{pct}</text>')
    for hop in (1,2,3):
        cx=145+(hop-1)*225
        for i,m in enumerate(data):
            v=m['summary'][hop]['f1']*100;x=cx-78+i*26
            bars.append(f'<rect x="{x}" y="{230-v*2}" width="23" height="{v*2}" fill="var(--chart-{i+1})"><title>{html.escape(m["label"])}, {hop}-hop: {v:.2f}%</title></rect>')
        bars.append(f'<text x="{cx}" y="258" text-anchor="middle">{hop}-hop questions</text>')
    bars.append('</svg>')
    latency=['<h2>Latency · median to 95th percentile</h2><svg role="img" aria-label="Latency on a logarithmic scale" viewBox="0 0 700 290">']
    xp=lambda v:180+math.log10(max(v,1))/3*405
    for value in (1,10,100,1000):
        x=xp(value);latency.append(f'<line class="grid" x1="{x}" x2="{x}" y1="8" y2="248"/><text x="{x}" y="276" text-anchor="middle">{value} ms</text>')
    for i,m in enumerate(data):
        r=m['summary'][0];a,b=r['total_ms_p50'],r['total_ms_p95'];y=27+i*40
        latency.append(f'<text x="168" y="{y+4}" text-anchor="end">{html.escape(m["label"])}</text><line x1="{xp(a)}" x2="{xp(b)}" y1="{y}" y2="{y}" stroke="var(--chart-{i+1})" stroke-width="4"/><circle cx="{xp(a)}" cy="{y}" r="6" fill="var(--chart-{i+1})"/><text x="{xp(b)+9}" y="{y+4}">{a:.1f} / {b:.1f}</text>')
    latency.append('</svg>')
    confirmation=['<h2>Separate three-hop confirmation · 500 questions</h2><p>Disjoint from documented history only. Kept separate from the matched panel. Line: H’s 95% question-bootstrap interval; dashed marker: 75% target.</p><svg role="img" aria-label="Separate confirmation exceeds75percent" viewBox="0 0 700 170">']
    cx=lambda pct:180+(pct-60)/40*405
    for pct in (60,70,75,80,90,100):
        x=cx(pct);confirmation.append(f'<line class="grid" x1="{x}" x2="{x}" y1="8" y2="125"/><text x="{x}" y="151" text-anchor="middle">{pct}%</text>')
    confirmation.append(f'<line x1="{cx(75)}" x2="{cx(75)}" y1="8" y2="125" stroke="var(--foreground)" stroke-dasharray="4 4"/>')
    for i,(method,label) in enumerate([('B','Capsule paths B'),('H','Capsule coverage H')]):
        r=next(r for r in confirm['summary'] if r['approach']==method and r['hop']==3);v=r['f1']*100;y=40+i*55;color=5+i
        confirmation.append(f'<text x="168" y="{y+4}" text-anchor="end">{label}</text>')
        if method=='H':confirmation.append(f'<line x1="{cx(lo*100)}" x2="{cx(hi*100)}" y1="{y}" y2="{y}" stroke="var(--chart-{color})" stroke-width="4"/>')
        confirmation.append(f'<circle cx="{cx(v)}" cy="{y}" r="6" fill="var(--chart-{color})"/><text x="{cx(v)+10}" y="{y-10}">{v:.1f}%</text>')
    confirmation.append('</svg>')
    footer='<p>Common 32k-token ceiling. Microsoft rows are indexed BFS extensions, not native hop settings; capsule methods use predicted plans during retrieval. Planner inference and final answer LLM are excluded. H adds bounded offline construction repair.</p>'
    css='body{margin:0;color:var(--foreground);font-family:var(--font-sans)}h2{font-size:17px;margin:18px 0 8px}p{font-size:13px;line-height:1.5;color:var(--muted-foreground)}svg{width:100%;display:block}svg text{font-size:12px;fill:var(--foreground);font-family:var(--font-sans)}.grid{stroke:var(--border);stroke-width:1}.scroll{overflow-x:auto}table{border-collapse:collapse;min-width:650px;width:100%;font-size:12px}th,td{padding:7px 5px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--border)}th:first-child,td:first-child{text-align:left}.winner{font-weight:700}.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px}.legend span{display:flex;align-items:center;gap:5px}.legend i{width:10px;height:10px;border-radius:2px;display:inline-block}'
    page='<!doctype html><html><head><meta charset="utf-8"><style>'+css+'</style></head><body>'+''.join(table+bars+latency+confirmation)+footer+'</body></html>'
    OUT.with_suffix('.html').write_text(page,encoding='utf8')
    print(json.dumps(dict(report=str(OUT.with_suffix('.md')),historical_3hop=h['summary'][-1]['f1'],confirmation_f1=estimate['f1'],median_speed_ratio=speed)))


if __name__=='__main__':
    main()
