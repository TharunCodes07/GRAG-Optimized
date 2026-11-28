"""Package small audited results; never copy weights or natural QA rows to git."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'artifacts/cache/laya_followup/run'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as handle:
        while block:=handle.read(8*1024*1024):h.update(block)
    return h.hexdigest()


def main():
    names=['manifest','environment','packing_audit','pretrained_evaluation','pretrained_fixture_transfer',
           'head_curve','head_run','head_evaluation','head_fixture_transfer','top_curve','top_evaluation',
           'adapter_curve','adapter_run','adapter_evaluation','adapter_fixture_transfer',
           'sanity_adapter_curve','sanity_adapter_run','probe','precision','cheap_controls']
    names+=['wiki_train_manifest','head_wiki_control','head_last_evaluation','adapter_last_evaluation']
    names+=['data_audit','merge_audit']
    result={n:json.loads((RUN/f'{n}.json').read_text()) for n in names if (RUN/f'{n}.json').exists()}
    result['diagnostic_history']={}
    for version in ('label_audit_v1','label_audit_v2'):
        result['diagnostic_history'][version]={n:json.loads((RUN/version/f'{n}.json').read_text())
            for n in ('manifest','sanity_curve','sanity_top_curve','sanity_adapter_curve') if (RUN/version/f'{n}.json').exists()}
    archived_probe=RUN/'label_audit_v2/probe.json'
    if archived_probe.exists():
        result['diagnostic_history']['superseded_precision_probe']=dict(
            exclusion_reason='Early controls cast resident BF16 weights back to wider types. Fresh per-condition checkpoint loads in the root probe supersede these numerical comparisons.',
            measurements=json.loads(archived_probe.read_text()))
    result['artifact_sha256']={str(p.relative_to(RUN)):sha(p) for p in RUN.glob('*') if p.suffix in ('.jsonl','.safetensors')}
    qa=RUN/'qa/summary.json'
    if qa.exists():result['qa']=json.loads(qa.read_text())
    if (RUN/'qa/protocol.json').exists():result['qa_protocol']=json.loads((RUN/'qa/protocol.json').read_text())
    if (RUN/'qa/frozen_cases.json').exists():result['qa_frozen_cases']=json.loads((RUN/'qa/frozen_cases.json').read_text())
    if (RUN/'qa/model_residency.json').exists():result['qa_model_residency']=json.loads((RUN/'qa/model_residency.json').read_text())
    if (RUN/'qa/symbolic_summary.json').exists():result['qa_symbolic']=json.loads((RUN/'qa/symbolic_summary.json').read_text())
    if (RUN/'qa/cleanup.json').exists():result['cleanup']=json.loads((RUN/'qa/cleanup.json').read_text())
    if 'qa' in result:
        gate={}
        components={}
        for group,cases in result['qa']['groups'].items():
            base=cases['baseline'];gate[group]={}
            for name in ('full_graph_laya','capsules_laya'):
                row=cases[name]
                em=row['exact_match']/base['exact_match'] if base['exact_match']>0 else None
                f1=row['answer_set_f1']/base['answer_set_f1'] if base['answer_set_f1']>0 else None
                faster=row['latency_seconds']<base['latency_seconds']
                less_cpu=row['cpu_core_seconds']<base['cpu_core_seconds']
                less_proxy=row['combined_model_time_proxy_seconds']<base['combined_model_time_proxy_seconds']
                gate[group][name]=dict(em_retention=em,f1_retention=f1,
                    total_speedup=base['latency_seconds']/row['latency_seconds'],
                    cpu_ratio=row['cpu_core_seconds']/base['cpu_core_seconds'],
                    combined_model_time_ratio=row['combined_model_time_proxy_seconds']/base['combined_model_time_proxy_seconds'],
                    f1_and_measured_cost_point_pass=bool(f1 is not None and f1>=.8 and faster and less_cpu and less_proxy),
                    joint_em_f1_cost_target=None if em is None or f1 is None else bool(em>=.8 and f1>=.8 and faster and less_cpu and less_proxy))
            components[group]={}
            for scope in ('full_graph','capsules'):
                off,on=cases[scope+'_no_laya'],cases[scope+'_laya']
                components[group][scope+'_planner_effect']=dict(f1_difference=on['answer_set_f1']-off['answer_set_f1'],
                    total_seconds_difference=on['latency_seconds']-off['latency_seconds'],
                    cpu_seconds_difference=on['cpu_core_seconds']-off['cpu_core_seconds'])
            full,caps=cases['full_graph_laya'],cases['capsules_laya']
            components[group]['capsule_restriction_same_planner']=dict(f1_difference=caps['answer_set_f1']-full['answer_set_f1'],
                total_seconds_difference=caps['latency_seconds']-full['latency_seconds'],cpu_seconds_difference=caps['cpu_core_seconds']-full['cpu_core_seconds'])
        result['matched_gate']=gate
        result['component_effects']=components
        records=[json.loads(s) for s in (RUN/'qa/checkpoint.jsonl').read_text().splitlines()]
        result['qa_run_audit']=dict(measured_rows=len(records),unique_questions=len({r['sample_id'] for r in records}),
            unique_condition_question_pairs=len({(r['sample_id'],r['system']) for r in records}),
            low_memory_rows=sum(r['details']['low_memory'] for r in records),
            minimum_free_host_mib=min(min(r['details']['available_ram_before'],r['details']['available_ram_after']) for r in records)/2**20,
            driver_cpu_counter_unstable=sum(not r['details']['cpu_counter_stable'] for r in records),
            llm_generation_calls=len(records),
            laya_forward_calls=sum(r['details']['laya_usage'].get('forward_calls',0) for r in records),
            output_limit_hits_by_group={g:{n:x['output_limit_hits'] for n,x in cases.items()} for g,cases in result['qa']['groups'].items()},
            checkpoint_rows_sha256=sha(RUN/'qa/checkpoint.jsonl'))
        result['verdict']=dict(native_selector='PURSUE as an opt-in typed-native-graph experiment; substantial held-out learning and full-graph QA gains.',
            generic_capsule_default='BACK-OFF from making this a general production default: capsule restriction did not give a consistent benefit.',
            complete_objective='UNRESOLVED: every sampled baseline EM is zero; late QA is RAM-limited; no real document QA evaluation.',
            additional_quantization='Stopped at user request; trained INT8 remains unmeasured.')
    if (RUN/'qa/blocked.json').exists():result['qa_blocked']=json.loads((RUN/'qa/blocked.json').read_text())
    result['claim_boundaries']=['Candidate/path accuracy is not answer accuracy.',
        'Answer-level QA uses only the movie KB; the factual 2Wiki TRAIN supplement and fictional fixtures are not real document-QA evaluations.',
        'Corrected repository hybrid baseline, not a verified published GRAG reproduction.',
        'Elapsed GPU/model time and CPU counters are work proxies, not FLOPs or energy.',
        'Temperature is fitted on TRAIN-held-out validation also used for model selection; calibration quality there is optimistic.',
        'Explicit none option is supervised; the unused action/escalation head is not trained or treated as a calibrated router.']
    from report_laya_document_transfer import collect
    transfer=collect()
    if all(n in transfer for n in ('2wiki','multihop_rag')):
        result['document_transfer']=transfer
        result['claim_boundaries'][1]='Real 2Wiki and MultiHop-RAG QA uses a distinct zero-shot source-bundle role of the frozen MetaQA-path-trained checkpoint; it does not establish trained semantic document planning.'
        if 'verdict' in result:
            result['verdict']['complete_objective']='NOT ESTABLISHED: both document datasets miss sampled quality targets; MetaQA baseline EM is zero and its EM retention remains undefined.'
            result['verdict']['document_transfer']='BACK-OFF from a general document default: both frozen source-selection conditions miss 80% relative EM/F1 on both real document datasets. This is a distinct zero-shot role, not trained document path planning.'
    # Keep compact raw numbers and complete learning curves for review.
    (ROOT/'docs/laya_followup_metrics.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(3,1,figsize=(8,10))
    for n,label in [('head_curve','Frozen head'),('top_curve','Top two'),('adapter_curve','Rank-8 adapters')]:
        if n not in result:continue
        h=result[n]['history'];x=[r['updates'] for r in h]
        axes[0].plot(x,[r['online_train_loss'] for r in h],label=label+' train')
        axes[0].plot(x,[r['validation']['loss'] for r in h],linestyle='--',label=label+' validation')
        axes[1].plot(x,[r['train_probe']['accuracy'] for r in h],label=label+' train probe')
        axes[1].plot(x,[r['validation']['accuracy'] for r in h],linestyle='--',label=label+' validation')
    axes[0].set(title='Learning loss',xlabel='Updates within rung',ylabel='Cross-entropy')
    axes[1].set(title='Dynamic-choice learning',xlabel='Updates within rung',ylabel='Accuracy',ylim=(0,1.02))
    if 'precision' in result:
        conditions=result['precision']['conditions'];keys=[k for k in ('reference','fp16','bf16','int8') if k in conditions]
        axes[2].bar(keys,[conditions[k]['total_ms']['p50'] for k in keys],color=['#64748b','#0d9488','#38bdf8','#f59e0b'][:len(keys)])
        axes[2].set(title='Same trained checkpoint',xlabel='Resident precision',ylabel='Complete query median (ms)')
    for ax in axes:
        ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    axes[0].legend(fontsize=8);axes[1].legend(fontsize=8)
    fig.tight_layout();fig.savefig(ROOT/'docs/laya_followup_curves.png',dpi=150);plt.close(fig)
    if 'qa' in result:
        fig,axes=plt.subplots(3,2,figsize=(9,9))
        names=['baseline','full_graph_no_laya','full_graph_laya','capsules_no_laya','capsules_laya']
        labels=['Base','Full','Full+L','Caps','Caps+L']
        colors=['#64748b','#94a3b8','#0d9488','#f59e0b','#0284c7']
        for i,(group,cases) in enumerate(result['qa']['groups'].items()):
            for col,metric in enumerate(('answer_set_f1','latency_seconds')):
                values=[cases[n][metric]*(100 if col==0 else 1) for n in names]
                axes[i,col].bar(labels,values,color=colors)
                axes[i,col].set_title(group.replace('metaqa_','MetaQA ')+( ': answer F1' if col==0 else ': total query time'),fontsize=11)
                axes[i,col].set_ylabel('%' if col==0 else 'seconds')
                axes[i,col].grid(axis='y',alpha=.2);axes[i,col].set_axisbelow(True)
                if col==0:
                    axes[i,col].set_ylim(0,100)
                    axes[i,col].axhline(cases['baseline']['answer_set_f1']*80,color='#dc2626',linestyle='--',linewidth=1)
        fig.suptitle('Fresh matched LLM gate: 6 questions per hop\nRed line: 80% of baseline F1. Baseline EM is zero; late queries are RAM-limited.',fontsize=11)
        fig.tight_layout(rect=(0,0,1,.94));fig.savefig(ROOT/'docs/laya_followup_qa.png',dpi=150);plt.close(fig)
        def svg_chart(cases,metric):
            quality=metric=='answer_set_f1'
            values=[cases[n][metric]*(100 if quality else 1) for n in names]
            maximum=100 if quality else max(values)*1.17
            svg=['<svg viewBox="0 0 340 220" role="img" aria-label="'+('Answer F1' if quality else 'Total query seconds')+'">']
            svg+=['<text x="8" y="16" class="label">'+('Answer F1 (%)' if quality else 'Total query time (seconds)')+'</text>']
            for fraction in (0,.5,1):
                y=175-fraction*140
                svg+=[f'<line x1="28" x2="337" y1="{y}" y2="{y}" class="grid"/><text x="2" y="{y+4}" class="tick">{maximum*fraction:.0f}</text>']
            for j,value in enumerate(values):
                x=38+j*60;y=175-value/maximum*140
                svg+=[f'<rect x="{x}" y="{y:.2f}" width="38" height="{175-y:.2f}" fill="var(--chart-{j+1})"/><text x="{x+19}" y="{y-6:.2f}" text-anchor="middle" class="value">{value:.1f}</text><text x="{x+19}" y="199" text-anchor="middle" class="tick">{labels[j]}</text>']
            if quality:
                y=175-cases['baseline'][metric]*80/maximum*140
                svg+=[f'<line x1="28" x2="337" y1="{y:.2f}" y2="{y:.2f}" class="target"/>']
            return ''.join(svg)+'</svg>'
        sections=''.join('<section><p><strong>'+g.replace('metaqa_','MetaQA ')+'</strong> - 6 fresh test questions'+(' / RAM-limited timing' if g.endswith('3hop') else '')+'</p><div class="charts">'+svg_chart(c,'answer_set_f1')+svg_chart(c,'latency_seconds')+'</div></section>' for g,c in result['qa']['groups'].items())
        html='''<!doctype html><html><head><meta charset="utf-8"><style>
body{font-family:var(--font-sans);color:var(--foreground);margin:0}p{line-height:1.45;color:var(--muted-foreground)}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:12px}svg{width:100%;height:220px}.label,.value{fill:var(--foreground);font:13px var(--font-sans)}.tick{fill:var(--muted-foreground);font:11px var(--font-sans)}.grid{stroke:var(--border);stroke-width:1}.target{stroke:var(--destructive);stroke-dasharray:5 4;stroke-width:1.5}strong{color:var(--foreground)}section{border-bottom:1px solid var(--border)}
@media(max-width:520px){.charts{grid-template-columns:1fr}}
</style></head><body><p><strong>Training worked; the complete target remains unresolved.</strong> Full and Caps are planner-free controls; +L adds the same trained Laya planner. Caps restricts traversal to selected edge IDs. Dashed line: 80% of baseline F1.</p>'''+sections+'''
<p>All 90 condition/query runs completed. Every baseline EM is zero, so EM retention is undefined. This small MetaQA gate is not cross-domain proof. INT8 work was stopped at your request.</p></body></html>'''
        (ROOT/'docs/laya_followup_comparison.html').write_text(html,encoding='utf8')
    print(json.dumps(dict(metrics=str(ROOT/'docs/laya_followup_metrics.json'),bytes=(ROOT/'docs/laya_followup_metrics.json').stat().st_size)))


if __name__=='__main__':main()
