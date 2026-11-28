"""Small fresh-test matched LLM gate; run only AFTER follow-up selection.

Baseline is corrected repository hybrid. The other four cases form a 2x2
planner/scope ablation over the common optimized graph/context implementation.
All paths in the capsules condition are asserted to stay inside allowed IDs.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict,replace
import gc
import hashlib
import json
from pathlib import Path
import random
import time
import urllib.request
import sys
from types import SimpleNamespace

from laya_followup import ROOT,OUT,DATA,load,restore,merge_adapters,masked,seed_of,packed,KEYS,NativeKB,make_request,read_rows,SEED


class DynamicPlanner:
    def __init__(self,model,tok,kb,dtype):self.model,self.tok,self.kb,self.dtype=model,tok,kb,dtype;self.last={}

    def predict(self,question,top_k=1):
        import torch
        t=time.perf_counter()
        candidates,_=self.kb.candidates(question,seed_of(question),limit=13)
        order_seed=SEED+int(hashlib.sha256(question.encode()).hexdigest()[:8],16)
        request,mapping=make_request(masked(question),candidates,random.Random(order_seed))
        b=packed(self.tok,[request]);args=[b[k].to('cuda') for k in KEYS]
        torch.cuda.synchronize();inferred_at=time.perf_counter()
        with torch.inference_mode(),torch.autocast('cuda',dtype=self.dtype):z,_=self.model(*args)
        torch.cuda.synchronize()
        p=z[0].float().softmax(-1);plan=mapping[list(mapping)[int(p.argmax())]]
        self.last=dict(forward_calls=1,planner_ms=(time.perf_counter()-t)*1000,
            inference_ms=(time.perf_counter()-inferred_at)*1000,abstained=plan is None)
        return [([(r.upper(),d) for r,d in plan],float(p.max()))] if plan else []


def main():
    ap=argparse.ArgumentParser(__doc__);ap.add_argument('--per-hop',type=int,default=6)
    ap.add_argument('--out',type=Path,default=OUT/'qa');ap.add_argument('--data',type=Path,default=DATA)
    args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    import torch
    import psutil
    from threadpoolctl import threadpool_limits
    from src.adapters.datasets.metaqa import MetaQADatasetAdapter,MetaQADatasetConfig
    from src.adapters.embedding import OllamaEmbeddingAdapter,OllamaEmbeddingConfig,local_embedding_cache_namespace
    from src.adapters.llm import OllamaLLM,OllamaLLMConfig
    from scripts import benchmark_framework as fw
    from src.evaluation.framework_metrics import QueryCPUCounter
    from src.evaluation import evaluate_record
    from laya_path_pilot import stats,write_json
    torch.set_num_threads(4)
    selected=json.loads((OUT/'precision.json').read_text())
    best=selected['best_checkpoint']
    precision=selected.get('recommended_float','fp16')
    # Freeze exact settings and random sampling before reading test answers.
    protocol=dict(checkpoint=best,checkpoint_sha256=hashlib.sha256((OUT/f'{best}_best.safetensors').read_bytes()).hexdigest(),
        per_hop=args.per_hop,seed=SEED+99,precision=precision,generator='qwen2:1.5b',temperature=0,num_predict=512,
        generator_seed=42,num_ctx=8192,num_batch=128,
        context=6000,scope=['full_graph','capsules'],plan_threshold=0.,answer_contract='set',
        baseline='corrected repository hybrid, not verified published GRAG',quality_target='>=80% relative EM/F1; zero denominator undefined')
    with urllib.request.urlopen('http://127.0.0.1:11434/api/tags',timeout=15) as response:
        protocol['model_digests']={m['name']:m['digest'] for m in json.load(response)['models']
            if m['name'] in ('qwen2:1.5b','nomic-embed-text','nomic-embed-text:latest')}
    with urllib.request.urlopen('http://127.0.0.1:11434/api/version',timeout=15) as response:protocol['ollama']=json.load(response)
    write_json(out/'protocol.json',protocol)
    excluded=set()
    prior_reports=Path('D:/Coding/S7/grag-semantic-fix/reports')
    for phase in ('framework_v8','matched_v7'):
        for path in (prior_reports/phase).rglob('retrieval_records.jsonl'):
            with path.open(encoding='utf8') as f:
                for line in f:excluded.add(json.loads(line)['sample_id'])
    groups={};bundle=None
    for hop in (1,2,3):
        loaded=MetaQADatasetAdapter(MetaQADatasetConfig(root=args.data,hop=f'{hop}-hop',split='test')).load()
        candidates=[s for s in loaded.eval_samples if s.id not in excluded]
        groups[f'metaqa_{hop}hop']=random.Random(SEED+99+hop).sample(candidates,args.per_hop)
        if bundle is None:bundle=loaded
        else:del loaded
    embedding=fw.MeasuredEmbedding(OllamaEmbeddingAdapter(OllamaEmbeddingConfig(model='nomic-embed-text',base_url='http://127.0.0.1:11434',keep_alive='30m',batch_size=64,options={'num_gpu':999},timeout_seconds=180)),
        cache_path=OUT/'embeddings.sqlite3',namespace=local_embedding_cache_namespace('nomic-embed-text'),model_name='nomic-embed-text',cache_queries=False,
        seed_cache='D:/Coding/S7/grag-semantic-fix/artifacts/cache/embeddings.sqlite3')
    llm=OllamaLLM(OllamaLLMConfig(model='qwen2:1.5b',base_url='http://127.0.0.1:11434',temperature=0,num_predict=512,keep_alive='30m',timeout_seconds=180,
        default_options={'num_gpu':999,'num_ctx':8192,'num_batch':128,'seed':42}))
    # Load the actual repository cases, with an explicit absolute data root.
    original_inputs=fw.load_inputs
    fw.load_inputs=lambda dataset,config:(bundle,groups,fw.DATASETS['metaqa_1hop']['normal_config'],'set')
    model=None
    try:
        with threadpool_limits(limits=4),fw.prevent_sleep():
            config=SimpleNamespace(phase='test',output=str(out))
            bundle,groups,cases,indexes,contract=fw.build_cases('metaqa',config,embedding,llm,'capsule_balanced')
            base=cases['framework'];baseline=cases['baseline']
            # No generator inference overlaps selector training/benchmarks.
            model,tok,_=load(ROOT/'artifacts/cache/laya_followup/base',training=False)
            restore(model,OUT/f'{best}_best.safetensors')
            if getattr(model,'followup_adapters',False):merge_adapters(model)
            dtype=torch.float16 if precision=='fp16' else torch.bfloat16
            model.to(dtype=dtype).eval()
            kb=NativeKB(Path(json.loads((OUT/'manifest.json').read_text())['kb']),allow_repeated_relations=True)
            planner=DynamicPlanner(model,tok,kb,dtype)
            cases={'baseline':baseline}
            scope_audit={'planned_calls':0,'constrained_calls':0,'violations':0}
            for scope in ('full_graph','capsules'):
                for enabled in (False,True):
                    view=fw.clone_pipeline(base,config=replace(base.config,retrieval_scope=scope,plan_confidence_threshold=0.,
                        direct_seed_path_search=scope=='full_graph',seed_expansion_depth=1 if scope=='full_graph' else 0))
                    view.relation_planner=planner if enabled else None
                    view.followup_work={}
                    original=view.path_searcher.plan_paths
                    def checked(*a,_original=original,_view=view,**kw):
                        paths=_original(*a,**kw);allowed=kw.get('allowed_edge_ids')
                        _view.followup_work['planned_execution_calls']=_view.followup_work.get('planned_execution_calls',0)+1
                        scope_audit['planned_calls']+=1
                        if allowed is not None:
                            scope_audit['constrained_calls']+=1
                            for path in paths:
                                assert all(e.id in allowed for e in path.edges)
                        return paths
                    view.path_searcher.plan_paths=checked
                    original_search=view.path_searcher.search
                    def checked_search(*a,_original=original_search,_view=view,_scope=scope,**kw):
                        _view.followup_work['bounded_search_calls']=_view.followup_work.get('bounded_search_calls',0)+1
                        if _view.relation_planner is not None:
                            _view.followup_work['fallback_search_calls']=_view.followup_work.get('fallback_search_calls',0)+1
                        paths=_original(*a,**kw)
                        if _scope=='capsules':
                            assert kw.get('seed_graph') is None
                            allowed={e.id for c in kw['capsules'] for e in c.edges}
                            assert all(e.id in allowed for p in paths for e in p.edges)
                        return paths
                    view.path_searcher.search=checked_search
                    cases[f'{scope}_{"laya" if enabled else "no_laya"}']=view
            for pipeline in cases.values():pipeline.retrieve('Who directed [Moontide]?')
            llm.generate('Return only {"answers": []}',system_prompt='Answer using only the supplied evidence.')
            scope_audit.update(planned_calls=0,constrained_calls=0,violations=0)
            write_json(out/'frozen_cases.json',dict(protocol=protocol,indexes=indexes,
                sample_ids={g:[s.id for s in rows] for g,rows in groups.items()},cases={k:asdict(v.config) for k,v in cases.items()},
                free_host_mib=psutil.virtual_memory().available/2**20))
            with urllib.request.urlopen('http://127.0.0.1:11434/api/ps',timeout=15) as response:
                write_json(out/'model_residency.json',json.load(response))
            cpu=QueryCPUCounter();records=[]
            with (out/'checkpoint.jsonl').open('w',encoding='utf8') as checkpoint:
                for i,sample in enumerate([s for rows in groups.values() for s in rows]):
                    names=list(cases);names=names[i%len(names):]+names[:i%len(names)]
                    for name in names:
                        planner.last={}
                        if hasattr(cases[name],'followup_work'):cases[name].followup_work.clear()
                        torch.cuda.reset_peak_memory_stats()
                        record=fw.measure(name,cases[name],sample,'set',embedding,llm,cpu)
                        record.details['laya_usage']=dict(planner.last)
                        record.details['graph_execution_calls']=dict(getattr(cases[name],'followup_work',{}))
                        record.details['torch_peak_cuda_mib']=torch.cuda.max_memory_allocated()/2**20
                        record.details['free_cuda_mib']=torch.cuda.mem_get_info()[0]/2**20
                        record.details['combined_model_time_proxy_seconds']=record.details['model_service_seconds']+planner.last.get('inference_ms',0)/1000
                        records.append(record);checkpoint.write(json.dumps(record.to_dict())+'\n');checkpoint.flush()
                    print(json.dumps(dict(event='qa',completed=i+1,total=sum(map(len,groups.values())),free_host_mib=psutil.virtual_memory().available/2**20)),flush=True)
            samples={s.id:s for rows in groups.values() for s in rows}
            scored=[evaluate_record(samples[r.sample_id],r) for r in records]
            fw.write_evaluation_report(out,records=records,rows=scored,run_config=protocol)
            summary={}
            symbolic={}
            for group,samps in groups.items():
                ids={s.id for s in samps};summary[group]={}
                symbolic[group]={}
                for name in cases:
                    rr=[r for r in records if r.system==name and r.sample_id in ids]
                    ss=[r for r in scored if r['system']==name and r['sample_id'] in ids]
                    summary[group][name]=fw.quality_summary(rr,ss)
                    summary[group][name]['combined_model_time_proxy_seconds']=sum(r.details['combined_model_time_proxy_seconds'] for r in rr)/len(rr)
                    summary[group][name]['laya_forward_calls']=sum(r.details['laya_usage'].get('forward_calls',0) for r in rr)
                    summary[group][name]['laya_abstentions']=sum(r.details['laya_usage'].get('abstained',False) for r in rr)
                    summary[group][name]['fallback_search_calls']=sum(r.details['graph_execution_calls'].get('fallback_search_calls',0) for r in rr)
                    summary[group][name]['minimum_free_host_mib']=min(min(r.details['available_ram_before'],r.details['available_ram_after']) for r in rr)/2**20
                    summary[group][name]['minimum_free_cuda_mib']=min(r.details['free_cuda_mib'] for r in rr)
                    summary[group][name]['peak_torch_cuda_mib']=max(r.details['torch_peak_cuda_mib'] for r in rr)
                    if name in ('full_graph_laya','capsules_laya'):
                        from laya_native_dev_gate import score
                        scores=[score(json.loads(r.details.get('planner_symbolic_answer','{"answers": []}')).get('answers',[]),samples[r.sample_id].answers) for r in rr]
                        symbolic[group][name]=dict(n=len(scores),em=sum(s['em'] for s in scores)/len(scores),f1=sum(s['f1'] for s in scores)/len(scores))
            write_json(out/'summary.json',dict(groups=summary,scope_audit=scope_audit))
            write_json(out/'symbolic_summary.json',dict(boundary='Planned endpoints on the same fresh test questions, not common-LLM answer scores or a separate latency benchmark.',groups=symbolic))
    finally:
        fw.load_inputs=original_inputs
        if 'planner' in locals():planner.model=None
        if model is not None:del model
        gc.collect();torch.cuda.empty_cache()
        for name in ('qwen2:1.5b','nomic-embed-text'):
            req=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=json.dumps(dict(model=name,keep_alive=0)).encode(),headers={'Content-Type':'application/json'})
            try:
                with urllib.request.urlopen(req,timeout=30) as response:response.read()
            except Exception as e:print(f'unload {name}: {e}',flush=True)
        print(json.dumps(dict(event='qa_unloaded',cuda_allocated_mib=torch.cuda.memory_allocated()/2**20)),flush=True)


if __name__=='__main__':main()
