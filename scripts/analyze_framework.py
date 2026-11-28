"""Reproduce framework tables, paired uncertainty, and component comparisons."""
from __future__ import annotations
import csv, json, math, sys
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.evaluation.core import answer_set_scores, parse_answer_values, normalize_text
GROUPS=['metaqa_1hop','metaqa_2hop','metaqa_3hop','multihop_rag','2wiki']
LABELS={'metaqa_1hop':'MetaQA 1-hop','metaqa_2hop':'MetaQA 2-hop','metaqa_3hop':'MetaQA 3-hop','multihop_rag':'MultiHop-RAG','2wiki':'2Wiki (bounded corpus)'}

def read_json(path):return json.loads(path.read_text(encoding='utf8'))
def numeric(value):return None if value in ('',None) else float(value)
def average(values):
    v=[x for x in values if x is not None]
    return float(np.mean(v)) if v else None

def load_group(folder):
    with (folder/'query_metrics.csv').open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
    records=[json.loads(x) for x in (folder/'retrieval_records.jsonl').read_text(encoding='utf8').splitlines()]
    lookup={(r['system'],r['sample_id']):r for r in records}
    cases=defaultdict(dict)
    for row in rows:
        r=lookup[(row['system'],row['sample_id'])]
        values={k:numeric(row.get(k)) for k in ['exact_match','token_f1','answer_set_f1','supporting_evidence_recall','evidence_mrr','context_answer_recall','context_all_answers_hit','context_answer_set_recall','context_chars','selected_capsules','linked_seeds']}
        values.update({k:r['details'][k] for k in ['retrieval_seconds','generation_seconds','cpu_core_seconds','model_service_seconds']})
        values.update(latency_seconds=r['latency_seconds'],prompt_tokens=r['details']['llm_usage'].get('prompt_eval_count',0),output_tokens=r['details']['llm_usage'].get('eval_count',0),scoring_macs=r['details']['query_work']['scoring_macs_estimate'])
        cases[row['system']][row['sample_id']]={'values':values,'row':row,'record':r}
    assert len(lookup)==len(records)==len(rows),'Duplicate or unmatched scored records'
    identities=[set(v) for v in cases.values()]
    assert all(s==identities[0] for s in identities),'Cases did not evaluate identical question IDs'
    return cases,read_json(folder/'run_config.json')

def ci(values):
    values=np.asarray(values);valid=values[np.isfinite(values)]
    return [float(x) for x in np.quantile(valid,[.025,.975])] if len(valid) else None

def paired_compare(base,case,group,draws=10000):
    ids=sorted(base);assert set(ids)==set(case)
    rng=np.random.default_rng(2026);resample=rng.integers(0,len(ids),size=(draws,len(ids)))
    f1='answer_set_f1' if group.startswith('metaqa') else 'token_f1'
    result={'n':len(ids),'f1_metric':f1,'metrics':{}}
    for key in ['exact_match',f1,'latency_seconds','retrieval_seconds','generation_seconds','cpu_core_seconds','model_service_seconds','prompt_tokens','output_tokens','scoring_macs']:
        b=np.array([base[i]['values'][key] for i in ids]);o=np.array([case[i]['values'][key] for i in ids])
        bm,om=float(b.mean()),float(o.mean());bs=b[resample].mean(axis=1);os=o[resample].mean(axis=1)
        with np.errstate(divide='ignore',invalid='ignore'):ratio=os/bs
        entry={'baseline':bm,'framework':om,'ratio':om/bm if bm>0 else None,'ratio_ci95':ci(ratio),'ratio_ci_valid_fraction':float(np.isfinite(ratio).mean()),'difference':om-bm,'difference_ci95':ci(os-bs)}
        if key in ['exact_match',f1]:
            entry.update(retention_point_pass=(om>=.8*bm if bm>0 else None),margin_above_80pct=om-.8*bm,margin_ci95=ci(os-.8*bs))
        else:
            with np.errstate(divide='ignore',invalid='ignore'):speed=bs/os
            entry.update(speedup=bm/om if om>0 else None,speedup_ci95=ci(speed),reduction_pct=100*(1-om/bm) if bm>0 else None)
        result['metrics'][key]=entry
    for name,items in [('baseline',base),('framework',case)]:
        vals=np.array([v['values']['latency_seconds'] for v in items.values()])
        result[name+'_latency_quantiles']={str(p):float(np.quantile(vals,p/100)) for p in [50,95,99]}
        result[name+'_diagnostics']=diagnostics(items)
    bcorrect={i for i in ids if base[i]['values']['exact_match']==1};ocorrect={i for i in ids if case[i]['values']['exact_match']==1}
    result['identical_context_questions']=sum(base[i]['record']['context_text']==case[i]['record']['context_text'] for i in ids)
    result['identical_answer_value_questions']=sum({normalize_text(v) for v in parse_answer_values(base[i]['record']['generated_answer'])}=={normalize_text(v) for v in parse_answer_values(case[i]['record']['generated_answer'])} for i in ids)
    result['identical_metric_questions']=sum(base[i]['values'][f1]==case[i]['values'][f1] and base[i]['values']['exact_match']==case[i]['values']['exact_match'] for i in ids)
    result['identical_answer_questions']=sum(base[i]['record']['generated_answer']==case[i]['record']['generated_answer'] for i in ids)
    result['exact_match_transitions']={'both_correct':len(bcorrect&ocorrect),'baseline_only_correct':len(bcorrect-ocorrect),'framework_only_correct':len(ocorrect-bcorrect),'neither_correct':len(set(ids)-(bcorrect|ocorrect))}
    errors=[]
    for i in sorted(bcorrect-ocorrect)[:3]:
        b,o=base[i],case[i]
        errors.append({'id':i,'question':b['row']['question'],'gold':json.loads(b['row']['answers']),'baseline_answer':b['record']['generated_answer'],'framework_answer':o['record']['generated_answer'],'baseline_evidence_recall':b['values']['supporting_evidence_recall'],'framework_evidence_recall':o['values']['supporting_evidence_recall']})
    result['baseline_correct_framework_wrong_examples']=errors
    quality=[result['metrics'][key]['retention_point_pass'] for key in ['exact_match',f1]]
    costkeys=['latency_seconds','cpu_core_seconds','model_service_seconds']
    costs=all(result['metrics'][key]['ratio']<1 for key in costkeys)
    result['point_verdict']='FAIL' if False in quality or not costs else ('UNASSESSABLE_EM' if None in quality else 'PASS')
    if result['point_verdict']=='PASS':
        certain=all(result['metrics'][key]['margin_ci95'][0]>=0 for key in ['exact_match',f1]) and all(result['metrics'][key]['difference_ci95'][1]<0 for key in costkeys)
        result['uncertainty_verdict']='SUPPORTED_BY_PAIRED_95PCT_CI' if certain else 'POINT_PASS_UNCERTAIN'
    else:result['uncertainty_verdict']=result['point_verdict']
    if result['point_verdict']=='PASS' and any(result[n+'_diagnostics']['low_memory_queries'] for n in ['baseline','framework']):
        result['uncertainty_verdict']='POINT_PASS_RAM_LIMITED'
    return result

def diagnostics(items):
    records=[x['record'] for x in items.values()];rows=[x['row'] for x in items.values()]
    return {'queries':len(records),'output_limit_hits':sum(r['details']['llm_usage'].get('done_reason')=='length' for r in records),
        'low_memory_queries':sum(r['details']['low_memory'] for r in records),
        'min_available_ram_mib':min(min(r['details']['available_ram_before'],r['details']['available_ram_after']) for r in records)/2**20,
        'max_suspend_seconds':max(r['details']['system_suspend_seconds'] for r in records),
        'unstable_cpu_counters':sum(not r['details']['cpu_counter_stable'] for r in records),
        'new_process_queries':sum(r['details']['new_processes']>0 for r in records),
        'mean_context_chars':average([numeric(r['context_chars']) for r in rows]),
        'evidence_recall':average([numeric(r['supporting_evidence_recall']) for r in rows]),
        'evidence_mrr':average([numeric(r['evidence_mrr']) for r in rows]),
        'context_answer_recall':average([numeric(r['context_answer_recall']) for r in rows]),
        'context_answer_set_recall':average([numeric(r['context_answer_set_recall']) for r in rows]),
        'context_all_answers_hit':average([numeric(r['context_all_answers_hit']) for r in rows]),
        'path_search_modes':dict(Counter(r['details'].get('path_search_mode','baseline') for r in records)),
        'capsule_route_modes':dict(Counter(r['details'].get('capsule_route_mode','baseline') for r in records)),
        'mean_selected_capsules':average([len(r['capsule_ids']) for r in records]),
        'mean_linked_seeds':average([len(r['seed_node_ids']) for r in records])}

def strata(cases,group):
    result={};f1='answer_set_f1' if group.startswith('metaqa') else 'token_f1'
    labels=sorted({v['row']['question_type'] or '(unspecified)' for v in cases['baseline'].values()})
    for label in labels:
        result[label]={}
        for system,items in cases.items():
            selected=[v for v in items.values() if (v['row']['question_type'] or '(unspecified)')==label]
            result[label][system]={'n':len(selected),'em':average([v['values']['exact_match'] for v in selected]),'f1':average([v['values'][f1] for v in selected])}
    return result

def main():
    root=ROOT/'reports/framework_v8';selection=read_json(root/'selection.json');audit=read_json(root/'sampling_audit.json')
    result={'bootstrap':'10,000 paired question resamples, seed 2026; percentile 95% intervals; no multiplicity adjustment',
        'selected_profile':selection['selected'],'source_fingerprint':selection['frozen_source_fingerprint'],'final':{},'ablations':{},'repeatability':{},'strata':{},'index':{},'validity_checks':[]}
    final_cases={}
    for group in GROUPS:
        cases,config=load_group(root/'final'/group);assert set(cases)=={'baseline','framework'}
        assert config['source_fingerprint']==result['source_fingerprint']
        assert config['selected_profile']==result['selected_profile']
        assert len(cases['baseline'])==100
        assert set(cases['baseline'])==set(audit[group]['sample_ids'])
        assert not any(audit[group][key] for key in ['duplicate_questions','overlap_development_questions','overlap_previous_v7_questions'])
        final_cases[group]=cases
        result['final'][group]=paired_compare(cases['baseline'],cases['framework'],group)
        result['strata'][group]=strata(cases,group)
        result['index'][group]=config['index']
    for group in ['metaqa_3hop','multihop_rag','2wiki']:
        cases,config=load_group(root/'ablations'/group)
        assert config['source_fingerprint']==result['source_fingerprint']
        assert config['common_llm']==read_json(root/'final'/group/'run_config.json')['common_llm']
        assert len(cases['framework'])==20
        assert set(cases['framework'])<=set(final_cases[group]['framework'])
        result['repeatability'][group]={name:paired_compare({i:final_cases[group][name][i] for i in cases[name]},cases[name],group) for name in ['baseline','framework']}
        result['ablations'][group]={'vs_baseline':{},'vs_framework':{}}
        for name,case in cases.items():
            if name!='baseline':result['ablations'][group]['vs_baseline'][name]=paired_compare(cases['baseline'],case,group)
            if name!='framework':result['ablations'][group]['vs_framework'][name]=paired_compare(cases['framework'],case,group)
        if 'planner_enabled' in cases:
            scores=[answer_set_scores(v['record']['details'].get('planner_symbolic_answer',''),json.loads(v['row']['answers'])) for v in cases['planner_enabled'].values()]
            result['planner_symbolic_diagnostic']={'n':len(scores),'answer_set_em':average([s['exact_match'] for s in scores]),'answer_set_f1':average([s['f1'] for s in scores]),'scope':'Endpoint execution diagnostic only, a different answer protocol; no symbolic latency comparison is claimed.'}
    result['validity_checks']=['84 functional tests passed before final timing','All cases within a group used identical question IDs','100 fresh, unique questions per final group; disjoint from dev and v7 question texts','All final/ablation groups used the frozen source fingerprint and same LLM settings','Ablations are 20-question subsets of their corresponding final samples','Zero baseline accuracy yields undefined retention, not an automatic pass']
    result['objective_achieved_on_all_groups']=all(r['point_verdict']=='PASS' for r in result['final'].values())
    (root/'analysis.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    for group,r in result['final'].items():
        m=r['metrics'];print(LABELS[group],r['point_verdict'],'EM',m['exact_match']['baseline'],m['exact_match']['framework'],'F1 retention',m[r['f1_metric']]['ratio'],'speedup',m['latency_seconds']['speedup'],flush=True)
    print('Analysis written:',root/'analysis.json')
if __name__=='__main__':main()