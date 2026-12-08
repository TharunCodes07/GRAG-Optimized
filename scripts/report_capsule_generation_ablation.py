"""Render the measured construction-only study; no model calls or tuning."""
from __future__ import annotations
from collections import defaultdict
import argparse
import json
from pathlib import Path
import statistics


def latency_summary(records):
    """Summarize paired recorded components, not sums of marginal percentiles."""
    import numpy as np
    if not records:
        raise ValueError('Cannot summarize an empty latency sample')
    retrieval = np.array([r['query_ms'] for r in records], dtype=float)
    planning = np.array([r['fixed_planner_ms'] for r in records], dtype=float)
    if not np.isfinite([retrieval, planning]).all() or (retrieval < 0).any() or (planning < 0).any():
        raise ValueError('Latency components must be finite and nonnegative')
    result = {'n_observations': len(records)}
    for name, values in (('retrieval', retrieval), ('planning', planning),
                         ('planning_plus_retrieval', retrieval + planning)):
        result[name] = dict(mean_ms=float(values.mean()),
            p50_ms=float(np.percentile(values, 50)), p95_ms=float(np.percentile(values, 95)))
    return result


def paired_interval(records, variant, budget, metric, seed=701):
    import numpy as np
    by_variant=defaultdict(lambda:defaultdict(list))
    for r in records:
        if r['budget']==budget:
            by_variant[r['variant']][r['id']].append(r[metric])
    reference=by_variant['reference']; candidate=by_variant[variant]
    ids=sorted(reference.keys() & candidate.keys())
    # Average construction seeds inside each question; resample QUESTIONS.
    deltas=np.array([np.mean(candidate[i])-np.mean(reference[i]) for i in ids])
    rng=np.random.default_rng(seed)
    means=np.mean(deltas[rng.integers(0,len(deltas),(10000,len(deltas)))],axis=1)
    return dict(delta=float(deltas.mean()),low=float(np.percentile(means,2.5)),
                high=float(np.percentile(means,97.5)),unique_questions=len(ids))


def report(source, docs):
    from capsule_generation_ablation import aggregate
    result=json.loads((source/'results.json').read_text())
    rows=[]
    for p in source.glob('test_*.jsonl'):
        rows.extend(json.loads(line) for line in p.read_text().splitlines())
    test_ids=set(result['protocol']['test_ids'])
    rows=[r for r in rows if r['id'] in test_ids and r['variant'] in result['finalists']
          and r['seed'] in result['protocol']['construction_seeds']]
    expected=len(test_ids)*len(result['finalists'])*len(result['protocol']['construction_seeds'])*2
    assert len(rows)==expected and len({(r['id'],r['variant'],r['seed'],r['budget']) for r in rows})==expected
    dev_rows=[]
    for name in result['dev']:
        for seed in result['protocol']['construction_seeds']:
            path=source/f'dev_{name}_{seed}.jsonl'
            dev_rows.extend(json.loads(line) for line in path.read_text().splitlines())
    dev_ids=set(result['protocol']['dev_ids'])
    assert all(r['id'] in dev_ids and r['split']=='dev' for r in dev_rows)
    expected_dev=len(dev_ids)*len(result['dev'])*len(result['protocol']['construction_seeds'])*2
    assert len(dev_rows)==expected_dev and len({(r['id'],r['variant'],r['seed'],r['budget']) for r in dev_rows})==expected_dev
    result['latency'] = dict(
        method='Recorded per-question LAYA planning plus separately measured routing, union selection and execution. Combined mean/percentiles are calculated from each paired sum; this is reconstructed, not a fresh sequential end-to-end benchmark. No loading, construction, LLM, semantic embeddings or R-GCN time.',
        dev={name:{budget:latency_summary([r for r in dev_rows if r['variant']==name and r['budget']==budget])
            for budget in ('top8','edge1000')} for name in result['dev']},
        test={name:{budget:latency_summary([r for r in rows if r['variant']==name and r['budget']==budget])
            for budget in ('top8','edge1000')} for name in result['finalists']})
    result['paired_test_intervals']={name:{budget:{metric:paired_interval(rows,name,budget,metric)
        for metric in ('em','f1','recall','annotated_support_recall')} for budget in ('top8','edge1000')} for name in result['finalists']}
    result['test_by_hop']={name:{budget:{str(hop):aggregate([r for r in rows if r['variant']==name
        and r['budget']==budget and r['hop']==hop]) for hop in (1,2,3)} for budget in ('top8','edge1000')}
        for name in result['finalists']}
    result['seed_variability']={name:{budget:{str(seed):aggregate([r for r in rows if r['variant']==name
        and r['budget']==budget and r['seed']==seed]) for seed in result['protocol']['construction_seeds']}
        for budget in ('top8','edge1000')} for name in result['finalists']}
    overlap_path=source/'historical_overlap_audit.json'
    if overlap_path.exists():result['historical_overlap_audit']=json.loads(overlap_path.read_text())
    result['record_counts']=dict(dev=len(result['dev'])*len(result['protocol']['construction_seeds'])*len(result['protocol']['dev_ids'])*2,
        test=len(rows),unique_test_questions=len({r['id'] for r in rows}),
        test_truncated_predictions=sum(r['truncated'] for r in rows),test_truncated_support_scorers=sum(r['support_truncated'] for r in rows))
    equivalent=defaultdict(list)
    for name in result['dev']:
        equivalent[tuple(next(b['pickle_sha256'] for b in result['builds'] if b['variant']==name and b['seed']==seed)
            for seed in result['protocol']['construction_seeds'])].append(name)
    result['equivalent_variant_groups']=[names for names in equivalent.values() if len(names)>1]
    docs.mkdir(parents=True,exist_ok=True)
    (docs/'capsule_generation_metrics.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    best_top8=max(result['finalists'],key=lambda name:result['test'][name]['top8']['f1'])
    best_capped=max(result['finalists'],key=lambda name:result['test'][name]['edge1000']['f1'])
    top8=result['test'][best_top8]['top8'];capped=result['test'][best_capped]['edge1000']
    reference=result['test']['reference']
    lines=['# Capsule-generation ablation results','',
        '**Scope:** a native MetaQA symbolic construction diagnostic using a frozen, trained BF16 LAYA relationship-path selector. '
        'Every arm uses capsules. No unrestricted graph retrieval or baseline RAG arm is included. '
        'The study does not measure generated answers, semantic-router end-to-end performance, or document QA.','',
        f"Among the locked finalists, **{best_top8}** has the highest measured top-8 TEST F1: **{top8['f1']*100:.2f}%**, "
        f"versus {reference['top8']['f1']*100:.2f}% for the reference, using {top8['selected_edges']:.0f} versus {reference['top8']['selected_edges']:.0f} selected facts on average. "
        f"Under the 1,000-edge cap, **{best_capped}** has the highest measured F1: **{capped['f1']*100:.2f}%**, "
        f"versus {reference['edge1000']['f1']*100:.2f}% for reference. "
        'The paired intervals below show uncertainty; these rankings do not establish a universal production winner.','',
        '## Protocol','',
        f"The full indexed KB contains {result['graph']['nodes']:,} nodes and {result['graph']['edges']:,} typed directed facts. "
        f"Each split uses {result['protocol']['questions_per_hop']} independently sampled questions per hop (300 unique DEV and 300 unique TEST questions in this run). "
        'Three construction seeds repeat the same questions; they are not additional independent examples. '
        'Each split contains 300 distinct casefolded question texts, with zero identical question texts across the two sampled splits. '
        'Plans were predicted once from question text and the indexed schema, cached with checkpoint/base/planner-source/question hashes, '
        'and shared across all variants. The inherited LAYA candidate generator uses its seven declared native relation types; '
        'the indexed construction graph retains all nine repository relation types. This fixed candidate limit can cause errors in every arm. '
        'The predeclared design is in [capsule_ablation_design.md](capsule_ablation_design.md).','',
        'The common router is the repository `CapsuleIndex.exact_seed_candidates`, with exact bracketed entity linking and a ranked pool of 32 capsules. '
        'Semantic embeddings and R-GCN are disabled. Top-8 uses the first eight capsules. The matched-budget analysis greedily accepts whole capsules from the '
        'same ranked pool while keeping their union at or below 1,000 unique facts; oversized candidates are skipped. '
        'This is a common cap, not an assertion of identical realized work. No gold answer or relation label enters routing, construction, budget pruning or plan inference.','',
        'The stock capsule supergraph can use portal-derived adjacency to rank capsules; this is a routing signal only. '
        'Traversal still cannot use a portal fact outside the selected capsule union. '
        'Explicit LAYA abstention returns an empty answer in every arm. There is no fallback search. '
        'Execution follows the predicted directed plan using only selected capsule facts, forbids repeated fact use, keeps at most two distinct witnesses per endpoint, '
        'and caps eligible edge visits at 5,000. Original adjacency entries scanned for membership checks are counted separately.','',
        'All variants retain node-coverage repair and the same capsule validator. Degree changes anchor selection only: sampled betweenness used in growth remains fixed. '
        'Ordinary BFS changes neighbor ordering in both initial and coverage-fallback capsules. '
        'Boundary allowance is a fraction of the maximum capsule-node budget, not pairwise overlap or a bound on realized duplication. '
        'Louvain/label-propagation partition an unweighted simple undirected projection; original typed directed facts remain unchanged. '
        'Communities are split into disjoint connected BFS regions of at most 1,000 nodes before common capsule growth.','',
        '## Development screen','',
        'The 16-arm matrix varies partition algorithm/resolution, anchors, radius, size, boundary allowance, and expansion ordering. '
        'The reference uses bounded regions, coverage/connector anchors, radius 2, 250 nodes/900 edges, 0.15 boundary allowance and relation-balanced expansion. '
        '**Effective parameter coupling:** `large` and `boundary30` produced byte-identical serialized builds at every seed. '
        'Both permit 75 outside-region nodes (500×0.15 versus 250×0.30), and the other enlarged budgets did not bind separately here. '
        'Their equal scores are one effective construction outcome, not independent confirmations of two mechanisms. '
        'Parameters and exact sample IDs were written to the protocol before scoring. '
        'The best non-combination community algorithm, best bounded-region parameter variant and overall best DEV top-8 F1 were locked, plus reference, before TEST scoring. '
        'Ties prefer fewer selected edges, then stable variant name. No test-driven retuning followed.','',
        '| Variant | DEV top-8 F1 | DEV ≤1000-edge F1 | Top-8 selected edges | Build seconds, mean | Capsules, mean |',
        '|---|---:|---:|---:|---:|---:|']
    for name,value in sorted(result['dev'].items(),key=lambda item:-item[1]['top8']['f1']):
        builds=[b for b in result['builds'] if b['variant']==name]
        lines.append(f"| {name} | {100*value['top8']['f1']:.2f}% | {100*value['edge1000']['f1']:.2f}% | {value['top8']['selected_edges']:.0f} | {statistics.mean(b['seconds'] for b in builds):.2f} | {statistics.mean(b['capsules'] for b in builds):.0f} |")
    lines.extend(['','## Locked test results','',f"Finalists: {', '.join(result['finalists'])}.",'',
        '| Budget | Variant | EM | F1 | Answer recall | Annotated complete support | Selected edges | Retrieval p50 / p95 ms | Planning + retrieval p50 / p95 ms |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|'])
    for budget in ('top8','edge1000'):
        for name,values in result['test'].items():
            v=values[budget]
            latency=result['latency']['test'][name][budget]['planning_plus_retrieval']
            lines.append(f"| {budget} | {name} | {v['em']*100:.2f}% | {v['f1']*100:.2f}% | {v['recall']*100:.2f}% | {v['annotated_complete_support']*100:.2f}% | {v['selected_edges']:.0f} | {v['query_p50_ms']:.2f} / {v['query_p95_ms']:.2f} | {latency['p50_ms']:.2f} / {latency['p95_ms']:.2f} |")
    lines.extend(['','## Latency for every approach','',
        'Retrieval is measured routing, capsule-union selection and restricted graph execution. LAYA planning includes candidate creation, packing and model inference. '
        'Planning + retrieval adds the recorded planning time to each paired query measurement, then computes the mean and percentiles over those sums. '
        'It is a reconstructed sequential cost, not a fresh end-to-end measurement. Loading, offline construction, semantic embeddings and LLM generation are excluded. '
        'The same recorded planning times are reused across configurations; repeated seeds do not create independent planner measurements. '
        'Build time is reported separately. Tiny timing differences on the shared laptop do not establish a reliable speed advantage.',''])
    for budget in ('top8','edge1000'):
        lines.extend([f'### Development: {budget}','',
            '| Approach | F1 | Retrieval mean / p50 / p95 ms | Planning + retrieval mean / p50 / p95 ms | Mean build seconds |',
            '|---|---:|---:|---:|---:|'])
        for name in result['dev']:
            t=result['latency']['dev'][name][budget]
            a=t['retrieval'];b=t['planning_plus_retrieval']
            build_seconds=statistics.mean(x['seconds'] for x in result['builds'] if x['variant']==name)
            lines.append(f"| {name} | {result['dev'][name][budget]['f1']*100:.2f}% | {a['mean_ms']:.2f} / {a['p50_ms']:.2f} / {a['p95_ms']:.2f} | {b['mean_ms']:.2f} / {b['p50_ms']:.2f} / {b['p95_ms']:.2f} | {build_seconds:.2f} |")
        lines.append('')
    lines.extend(['','### Paired test differences against reference','',
        'Intervals resample the 300 paired questions after averaging the three seed observations within each question (10,000 bootstrap draws). '
        'These are descriptive, unadjusted 95% intervals for the locked finalists; they do not correct for multiple DEV comparisons.','',
        '| Budget | Variant | F1 difference, percentage points | 95% interval | Across-seed F1 range |',
        '|---|---|---:|---:|---:|'])
    for budget in ('top8','edge1000'):
        for name in result['finalists']:
            interval=result['paired_test_intervals'][name][budget]['f1']
            scores=[v['f1']*100 for v in result['seed_variability'][name][budget].values()]
            lines.append(f"| {budget} | {name} | {interval['delta']*100:+.2f} | [{interval['low']*100:+.2f}, {interval['high']*100:+.2f}] | {min(scores):.2f}–{max(scores):.2f}% |")
    lines.extend(['','## Construction cost and coverage','',
        'Build time includes centrality, region partitioning, capsule growth, repair, supergraph building and invariant checks. '
        'Graph loading and index materialization are excluded. When combinations reuse a partition already built in the process, their build time excludes that cached partition computation. '
        'This is recorded as warm construction reuse, not cold-build latency. '
        'Edge duplication means total stored edge memberships divided by distinct facts represented in at least one capsule. '
        'Node/edge memberships are storage proxies; pickle byte sizes include Python serialization and are not deployment RAM.','',
        '| Variant | Node coverage | Edge coverage | Edge memberships | Edge duplication | Serialized build MiB |',
        '|---|---:|---:|---:|---:|---:|'])
    for name in result['dev']:
        bs=[b for b in result['builds'] if b['variant']==name]
        mean=lambda k: statistics.mean(b[k] for b in bs)
        lines.append(f"| {name} | {mean('node_coverage')*100:.1f}% | {mean('edge_coverage')*100:.2f}% | {mean('edge_memberships'):.0f} | {mean('edge_duplication'):.2f}× | {mean('pickle_bytes')/2**20:.1f} |")
    lines.extend(['','## Interpretation and limits','',
        'Annotated complete support asks whether every gold answer entity has a fact-distinct witness following the annotated directed relation sequence inside the selected capsule facts. '
        'This scorer runs only after routing, budget selection and LAYA output execution; annotations never affect returned predictions or query timings. '
        'Annotated support recall is the fraction of gold answer endpoints with such a witness. '
        'It is not recall over every possible gold witness path; the benchmark does not enumerate that denominator. '
        'The separate complete_endpoint_coverage field in raw records uses the predicted LAYA plan and is answer-recall=1. '
        'Missing answers can reflect planner error, capsule omission, bounded execution or KB/annotation differences; this experiment isolates changes across capsule arms but does not classify every miss.','',
        f"Final records comprise {result['record_counts']['dev']:,} DEV and {result['record_counts']['test']:,} TEST condition/query observations. "
        f"TEST recorded {result['record_counts']['test_truncated_predictions']} truncated predicted-plan executions and {result['record_counts']['test_truncated_support_scorers']} truncated annotation scorers. "
        'Query timing covers routing, capsule-union selection and restricted plan execution. Cached planner time is excluded from those numbers and is recorded separately per question. '
        'There is no LLM generation time or end-to-end speedup claim. Timings come from one shared Windows laptop and are descriptive. '
        'DEVELOPMENT questions can overlap prior LAYA development exposure. '
        f"The historical audit found {len(result['protocol']['historical_exclusion']['dev_overlap'])}/300 DEV IDs in prior evaluation artifacts. "
        'The first proposed TEST sample contained 30 historical IDs and was replaced before any TEST scoring, solely to remove overlap. '
        f"The final TEST sample has {len(result['protocol']['historical_exclusion']['final_test_overlap'])}/300 exact-ID overlaps with the 3,611 historical IDs found in 212 available source files. "
        'This audit does not rule out duplicate wording or unavailable histories. '
        'No document corpus or retraining is included. A finding here does not establish natural document-QA gains.','',
        'Per-hop scores, seed-specific scores, hashes, frozen sample IDs, exact settings and environment versions are in '
        '[capsule_generation_metrics.json](capsule_generation_metrics.json). Raw per-question records and serialized builds remain under ignored '
        '`artifacts/cache/capsule_generation/`. Production capsule defaults remain unchanged.','',
        '## Reproduction','',
        'Use the LAYA environment prepared by `scripts/setup_laya_followup.ps1`. Install the opt-in study dependencies with '
        '`python -m pip install -e ".[capsule-study]"`. The versioned `capsule_generation_history_audit.json` freezes the historical exclusions; '
        'supply `--history-audit` to use a different audited input. `scripts/audit_capsule_history.py` can independently rebuild the audit from declared historical roots. '
        'Supply the pinned base and selected adapter delta:',
        '', '```powershell',
        'python scripts/capsule_generation_ablation.py --data <metaqa-root> --base <laya-base> --checkpoint <adapter_best.safetensors> --questions 100 --seeds 42 43 44',
        'python scripts/report_capsule_generation_ablation.py --input artifacts/cache/capsule_generation',
        'python -m pytest -q tests/test_capsule_generation_ablation.py','```',''])
    (docs/'capsule_generation_report.md').write_text('\n'.join(lines),encoding='utf8')
    # Transparent outer frame and theme-variable colors for the inline renderer.
    payload=json.dumps(dict(dev=result['dev'],test=result['test'],intervals=result['paired_test_intervals'],
        latency=result['latency'],builds={name:statistics.mean(x['seconds'] for x in result['builds'] if x['variant']==name)
            for name in result['dev']}))
    html='''<!doctype html><meta charset="utf-8"><style>
    :root{color-scheme:light dark}body{font:15px var(--font-sans,system-ui);background:transparent;color:var(--foreground);padding:0;margin:0}
    h2{font-size:19px}p{line-height:1.55}.note{color:var(--muted-foreground)}
    select{font:inherit;padding:7px;border-radius:7px;border:1px solid var(--border);background:var(--background);color:inherit}
    svg{width:100%;height:330px;overflow:visible}.axis{stroke:var(--border)}text{fill:var(--muted-foreground);font:16px var(--font-sans,system-ui)}.panel{padding:18px 0;border-top:1px solid var(--border)}
    #deltas svg{height:240px}#table{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:670px;font-size:13px}td,th{text-align:left;padding:7px;border-bottom:1px solid var(--border)}
    </style><p class="note">16 DEV variants · 300 unique TEST questions · 3 construction seeds · symbolic answers · strict capsule scope</p>
    <label>Retrieval budget <select id="budget"><option value="top8">Top 8 capsules</option><option value="edge1000">At most 1,000 unique selected edges</option></select></label>
    <section class="panel"><h2>Development: answer quality versus query cost</h2><label>Compare <select id="cost"><option value="planning_plus_retrieval">Planning + retrieval median (ms)</option><option value="retrieval">Retrieval-only median (ms)</option><option value="facts">Mean selected facts</option></select></label><p class="note">Each point is one configuration. Hover for its name and values. Planning + retrieval uses paired sums of separately recorded components; excludes model loading and LLM generation.</p><div id="scatter"></div></section>
    <section class="panel"><h2>Locked TEST finalists: paired F1 change from reference</h2><p class="note">Percentage points with descriptive 95% question-bootstrap intervals. Seeds are averaged within each question before resampling.</p><div id="deltas"></div><div id="table"></div></section>
    <p class="note">All latency is in milliseconds; build cost is offline seconds. The same recorded LAYA planning time is reused across approaches. Differences below a millisecond are descriptive on this shared laptop. Exact-seed router; semantic embeddings and R-GCN disabled. No LLM generation or fresh end-to-end benchmark.</p><script>
    const D=PAYLOAD;
    function draw(){const b=document.getElementById('budget').value,cost=document.getElementById('cost').value,dev=Object.entries(D.dev);
    const value=(n,v)=>cost==='facts'?v[b].selected_edges:D.latency.dev[n][b][cost].p50_ms,values=dev.map(([n,v])=>value(n,v)),span=Math.max(.1,Math.max(...values)-Math.min(...values));
    const minX=cost==='facts'?0:Math.max(0,Math.min(...values)-span*.15),maxX=Math.max(...values)+(cost==='facts'?Math.max(...values)*.12:span*.15),maxY=Math.max(...dev.map(([n,v])=>v[b].f1*100))*1.15;
    const label=cost==='facts'?'Mean unique selected facts':cost==='retrieval'?'Measured retrieval median (ms)':'Reconstructed planning + retrieval median (ms)';
    let s='<svg viewBox="0 0 920 330" role="img" aria-label="Development F1 versus selected query cost"><line class="axis" x1="60" y1="280" x2="880" y2="280"/><line class="axis" x1="60" y1="20" x2="60" y2="280"/>';
    for(let i=0;i<=4;i++){let x=60+i*205,y=280-i*65,tick=minX+(maxX-minX)*i/4;s+=`<text x="${x}" y="303" text-anchor="middle">${cost==='facts'?Math.round(tick):tick.toFixed(2)}</text><text x="48" y="${y+4}" text-anchor="end">${(maxY*i/4).toFixed(0)}%</text>`;}
    for(const[n,v]of dev){let x=60+820*(value(n,v)-minX)/(maxX-minX),y=280-260*v[b].f1*100/maxY;let color=n==='reference'?'var(--chart-3)':n.startsWith('louvain')?'var(--chart-2)':'var(--chart-1)';s+=`<circle cx="${x}" cy="${y}" r="6" fill="${color}" opacity=".88"><title>${n}: ${(v[b].f1*100).toFixed(2)}% F1; ${value(n,v).toFixed(2)} ${cost==='facts'?'facts':'ms'}; ${D.builds[n].toFixed(2)}s build</title></circle>`;}
    s+=`<text x="470" y="328" text-anchor="middle">${label} →</text><text x="65" y="13">F1 ↑</text></svg>`;document.getElementById('scatter').innerHTML=s;
    const names=Object.keys(D.test),ints=names.map(n=>D.intervals[n][b].f1),bound=Math.max(1,...ints.flatMap(v=>[Math.abs(v.low*100),Math.abs(v.high*100)]))*1.2;let x=v=>500+320*v/bound;
    s=`<svg viewBox="0 0 920 ${names.length*49+45}" role="img" aria-label="Paired test F1 differences"><line class="axis" x1="500" y1="5" x2="500" y2="${names.length*49}"/>`;
    names.forEach((n,i)=>{let v=ints[i],y=25+i*49;s+=`<text x="5" y="${y+4}">${n}</text><line x1="${x(v.low*100)}" y1="${y}" x2="${x(v.high*100)}" y2="${y}" stroke="var(--chart-1)" stroke-width="3"/><circle cx="${x(v.delta*100)}" cy="${y}" r="6" fill="var(--chart-1)"/><text x="850" y="${y+4}" text-anchor="end">${(v.delta*100).toFixed(2)} pp</text>`;});
    s+=`<text x="500" y="${names.length*49+25}" text-anchor="middle">0 = reference · left lower F1 · right higher F1</text></svg>`;document.getElementById('deltas').innerHTML=s;
    document.getElementById('table').innerHTML='<table><thead><tr><th>Finalist</th><th>TEST EM</th><th>TEST F1</th><th>Retrieval p50 / p95 ms</th><th>Planning + retrieval p50 / p95 ms</th><th>Mean build s</th></tr></thead><tbody>'+names.map(n=>{let v=D.test[n][b],t=D.latency.test[n][b],a=t.retrieval,z=t.planning_plus_retrieval;return `<tr><td>${n}</td><td>${(v.em*100).toFixed(1)}%</td><td>${(v.f1*100).toFixed(1)}%</td><td>${a.p50_ms.toFixed(2)} / ${a.p95_ms.toFixed(2)}</td><td>${z.p50_ms.toFixed(2)} / ${z.p95_ms.toFixed(2)}</td><td>${D.builds[n].toFixed(2)}</td></tr>`}).join('')+'</tbody></table>';
    }document.getElementById('budget').addEventListener('change',draw);document.getElementById('cost').addEventListener('change',draw);draw();</script>'''.replace('PAYLOAD',payload)
    (docs/'capsule_generation_comparison.html').write_text(html,encoding='utf8')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=Path('artifacts/cache/capsule_generation'))
    p.add_argument('--docs',type=Path,default=Path('docs'));args=p.parse_args();report(args.input,args.docs)
