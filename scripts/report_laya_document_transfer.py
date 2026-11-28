"""Compact cross-dataset answer results, separate from native path diagnostics."""
from __future__ import annotations
import hashlib
import json
import csv
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'artifacts/cache/laya_followup/run/document_transfer'
NAMES=['baseline','framework','full_bundles','full_bundles_laya','capsule_bundles','capsule_bundles_laya']
LABELS=['Baseline','Framework','Full','Full + Laya','Caps','Caps + Laya']


def collect():
    result={}
    for dataset in ('2wiki','multihop_rag'):
        folder=RUN/dataset
        if not (folder/'summary.json').exists():continue
        item=json.loads((folder/'summary.json').read_text())
        for name in ('protocol','frozen_cases','model_residency'):
            item[name]=json.loads((folder/f'{name}.json').read_text())
        rows=[json.loads(line) for line in (folder/'checkpoint.jsonl').read_text().splitlines()]
        item['run_audit']=dict(unique_pairs=len({(r['sample_id'],r['system']) for r in rows}),
            generator_calls=len(rows),embedding_calls=sum(len(r['details']['embedding_usage']) for r in rows),
            selector_forwards=sum(r['details']['selector_usage'].get('forward_calls',0) for r in rows),
            peak_torch_cuda_mib=max(r['details']['torch_peak_cuda_mib'] for r in rows),
            minimum_free_cuda_mib=min(r['details']['free_cuda_mib'] for r in rows),
            checkpoint_sha256=hashlib.sha256((folder/'checkpoint.jsonl').read_bytes()).hexdigest())
        # Sensitivity only: omit a question if ANY of its six conditions had
        # low RAM. Keep every measured row in the primary result above.
        flagged={r['sample_id'] for r in rows if r['details']['low_memory']}
        with (folder/'query_metrics.csv').open(encoding='utf8',newline='') as handle:
            good=[r for r in csv.DictReader(handle) if r['sample_id'] not in flagged]
        item['unflagged_matched_sensitivity']=dict(questions=len({r['sample_id'] for r in good}),
            selection='Exclude whole question if any condition has available RAM below 768 MiB; post-hoc resource sensitivity, not primary sample.',
            conditions={name:{k:statistics.mean(float(r[k]) for r in good if r['system']==name)
                for k in ('exact_match','token_f1','latency_seconds')} for name in NAMES})
        oracle=json.loads((folder/'candidate_oracle.json').read_text())
        item['candidate_scoring']={}
        for name in NAMES[2:]:
            rr=[r for r in oracle if r['system']==name]
            numeric=[r for r in rr if r['candidate_evidence_recall_max'] is not None]
            item['candidate_scoring'][name]=dict(scored_questions=len(numeric),
                mean_best_bundle_support_recall=statistics.mean(r['candidate_evidence_recall_max'] for r in numeric) if numeric else None,
                mean_chosen_bundle_support_recall=statistics.mean(r['chosen_evidence_recall'] for r in numeric) if numeric else None,
                questions_with_complete_bundle=sum(r['candidate_evidence_recall_max']==1 for r in numeric),
                questions_with_no_support_in_any_bundle=sum(r['candidate_evidence_recall_max']==0 for r in numeric))
        base=item['conditions']['baseline'];item['relative_baseline_gate']={}
        for name in NAMES[1:]:
            row=item['conditions'][name]
            em=row['exact_match']/base['exact_match'] if base['exact_match']>0 else None
            f1=row['token_f1']/base['token_f1'] if base['token_f1']>0 else None
            cost=row['latency_seconds']<base['latency_seconds'] and row['cpu_core_seconds']<base['cpu_core_seconds'] and row['combined_model_time_proxy_seconds']<base['combined_model_time_proxy_seconds']
            item['relative_baseline_gate'][name]=dict(em_retention=em,f1_retention=f1,
                total_speedup=base['latency_seconds']/row['latency_seconds'],
                cpu_ratio=row['cpu_core_seconds']/base['cpu_core_seconds'],
                combined_model_time_ratio=row['combined_model_time_proxy_seconds']/base['combined_model_time_proxy_seconds'],
                joint_target=None if em is None or f1 is None else bool(em>=.8 and f1>=.8 and cost))
        item['component_effects']={}
        for scope in ('full_bundles','capsule_bundles'):
            off,on=item['conditions'][scope],item['conditions'][scope+'_laya']
            item['component_effects'][scope+'_selector']=dict(em_difference=on['exact_match']-off['exact_match'],
                f1_difference=on['token_f1']-off['token_f1'],total_seconds_difference=on['latency_seconds']-off['latency_seconds'],
                cpu_seconds_difference=on['cpu_core_seconds']-off['cpu_core_seconds'])
        full,caps=item['conditions']['full_bundles_laya'],item['conditions']['capsule_bundles_laya']
        item['component_effects']['capsule_scope_same_selector']=dict(em_difference=caps['exact_match']-full['exact_match'],
            f1_difference=caps['token_f1']-full['token_f1'],total_seconds_difference=caps['latency_seconds']-full['latency_seconds'])
        result[dataset]=item
    if (RUN/'cleanup.json').exists():result['cleanup']=json.loads((RUN/'cleanup.json').read_text())
    return result


def main():
    result=collect()
    (ROOT/'docs/laya_document_transfer_metrics.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    if not all(n in result for n in ('2wiki','multihop_rag')):raise RuntimeError('Both real document gates must finish before reporting')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors=['#64748b','#8b5cf6','#94a3b8','#0d9488','#f59e0b','#0284c7']
    fig,axes=plt.subplots(2,2,figsize=(11,7))
    sections=[]
    for i,(dataset,title) in enumerate([('2wiki','2WikiMultiHopQA'),('multihop_rag','MultiHop-RAG')]):
        cases=result[dataset]['conditions']
        charts=[]
        for col,metric in enumerate(('token_f1','latency_seconds')):
            quality=metric=='token_f1';values=[cases[n][metric]*(100 if quality else 1) for n in NAMES]
            axes[i,col].bar(LABELS,values,color=colors)
            axes[i,col].set_title(title+(': token F1' if quality else ': total query time'))
            axes[i,col].set_ylabel('%' if quality else 'seconds');axes[i,col].tick_params(axis='x',labelsize=8,rotation=15)
            axes[i,col].grid(axis='y',alpha=.2);axes[i,col].set_axisbelow(True)
            if quality:axes[i,col].set_ylim(0,100);axes[i,col].axhline(cases['baseline'][metric]*80,color='#dc2626',linestyle='--',linewidth=1)
            maximum=100 if quality else max(values)*1.2
            svg=['<svg viewBox="0 0 350 220" role="img" aria-label="'+('Token F1' if quality else 'Total seconds')+'">']
            svg+=['<text x="6" y="16" class="value">'+('Token F1 (%)' if quality else 'Total query time (seconds)')+'</text>']
            for fraction in (0,.5,1):
                y=175-140*fraction
                tick=f'{maximum*fraction:.0f}' if quality else f'{maximum*fraction:.1f}'
                svg+=[f'<line x1="26" x2="348" y1="{y}" y2="{y}" class="grid"/><text x="1" y="{y+4}" class="tick">{tick}</text>']
            for j,value in enumerate(values):
                x=32+j*53;y=175-value/maximum*140
                value_label=f'{value:.1f}' if quality else f'{value:.2f}'
                svg+=[f'<rect x="{x}" y="{y:.2f}" width="34" height="{175-y:.2f}" fill="var(--chart-{j+1})"/><text x="{x+17}" y="{y-6:.2f}" text-anchor="middle" class="value">{value_label}</text><text x="{x+17}" y="196" text-anchor="middle" class="tick">{["Base","FW","Full","Full+L","Caps","Caps+L"][j]}</text>']
            if quality:
                y=175-cases['baseline'][metric]*80/maximum*140
                svg+=[f'<line x1="26" x2="348" y1="{y:.2f}" y2="{y:.2f}" class="target"/>']
            charts.append(''.join(svg)+'</svg>')
        sections.append('<section><p><strong>'+title+'</strong> - 20 fresh labeled questions</p><div class="charts">'+''.join(charts)+'</div></section>')
    fig.suptitle('Frozen MetaQA-trained Laya: zero-shot source-bundle transfer\nDifferent role from typed path planning; red line is 80% of baseline F1.',fontsize=11)
    fig.tight_layout(rect=(0,0,1,.93));fig.savefig(ROOT/'docs/laya_document_transfer.png',dpi=150);plt.close(fig)
    html='''<!doctype html><html><head><meta charset="utf-8"><style>
body{font-family:var(--font-sans);color:var(--foreground);margin:0}p{line-height:1.45;color:var(--muted-foreground)}strong{color:var(--foreground)}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:12px}svg{width:100%;height:220px}.value{fill:var(--foreground);font:12px var(--font-sans)}.tick{fill:var(--muted-foreground);font:10px var(--font-sans)}.grid{stroke:var(--border);stroke-width:1}.target{stroke:var(--destructive);stroke-dasharray:5 4}section{border-bottom:1px solid var(--border)}
@media(max-width:520px){.charts{grid-template-columns:1fr}}
</style></head><body><p><strong>Real document QA transfer test.</strong> Same frozen trained Laya, same local generator, six conditions per question. FW is the existing optimized framework. Full/Caps are matched source-bundle controls; +L adds Laya. Caps restricts source candidates to selected capsules. Dashed line: 80% of baseline F1.</p>'''+''.join(sections)+'''<p>20 questions per dataset; point estimates with limited generality. This is zero-shot source selection, not a trained semantic document planner. No further integer quantization or test-driven retraining.</p></body></html>'''
    (ROOT/'docs/laya_document_transfer.html').write_text(html,encoding='utf8')
    print(json.dumps({n:dict(gate=r['relative_baseline_gate'],components=r['component_effects'],audit=r['run_audit']) for n,r in result.items() if n in ('2wiki','multihop_rag')}))


if __name__=='__main__':main()
