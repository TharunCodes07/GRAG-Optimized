"""Frozen Laya document-transfer gate, distinct from typed native-path QA.

Choose among bundles of retrieved SOURCE TEXT. Co-occurrence is never renamed
as a semantic predicate. This role was not trained by the MetaQA experiment.
No gold answers/support/type labels enter retrieval, cues, bundles or selection.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict,replace
import gc
import hashlib
import json
from pathlib import Path
import random
import re
import time
import urllib.request

from laya_followup import ROOT,OUT,DATA,SEED,load,restore,merge_adapters,packed,KEYS,write_json,stats


def bundle_indices(size):
    """Fixed small bundles; all choices come from the same retrieved pool."""
    layouts=((0,1),(0,2,3),(0,4,5),(1,2,3,4))
    result=[]
    for layout in layouts:
        actual=tuple(i for i in layout if i<size)
        if actual and actual not in result:result.append(actual)
    return result


def source_cue(question,snippet,tokenizer,budget=14):
    """Extractive lexical sentence cue, never a generated fact or gold hint."""
    terms=set(re.findall(r'\w+',question.casefold()))-{'the','is','a','an','of','in','and','to','what','which'}
    sentences=re.split(r'(?<=[.!?])\s+|\n+',snippet.text)
    sentence=max(sentences,key=lambda s:len(terms&set(re.findall(r'\w+',s.casefold()))),default=snippet.text)
    title=str(snippet.metadata.get('title') or '').strip()
    title=tokenizer.decode(tokenizer.encode(title,add_special_tokens=False)[:5])
    cue=tokenizer.decode(tokenizer.encode(sentence,add_special_tokens=False)[:budget])
    return (title+': ' if title else '')+cue


class BundleSelector:
    def __init__(self,model,tok,dtype):self.model,self.tok,self.dtype=model,tok,dtype

    def select(self,question,bundles):
        import torch
        from laya.common import build_sequence
        from laya.train import to_internal
        started=time.perf_counter()
        descriptions=['SOURCE EVIDENCE: '+' -> '.join(source_cue(question,s,self.tok) for s in bundle) for bundle in bundles]
        choices=list(range(len(bundles)))+[None]
        rng=random.Random(SEED+int(hashlib.sha256(question.encode()).hexdigest()[:8],16));rng.shuffle(choices)
        mapping={f'c{i}':choice for i,choice in enumerate(choices)}
        criteria={k:descriptions[v] if v is not None else 'none: no supplied source bundle is useful' for k,v in mapping.items()}
        request=dict(state=question,questions={'path':dict(type='choice',
            instructions='Choose the source-evidence bundle most useful for answering the question. Choose none when no bundle helps. Do not answer the question.',criteria=criteria)})
        q=to_internal('path',request['questions']['path'])
        ids,markers,options,truncation=build_sequence(self.tok,question,q,512,384,return_stats=True,return_truncation_stats=True)
        safe=not truncation['truncated'] and options['options_distinct']==options['options'] and len(markers)==len(criteria)
        if not safe:
            return 0,dict(forward_calls=0,fallback_calls=1,abstained=True,packing_rejected=True,
                tokens=len(ids),options=options,truncation=truncation,selector_ms=(time.perf_counter()-started)*1000)
        batch=packed(self.tok,[request]);args=[batch[k].to('cuda') for k in KEYS]
        torch.cuda.synchronize();inference_started=time.perf_counter()
        with torch.inference_mode(),torch.autocast('cuda',dtype=self.dtype):logits,_=self.model(*args)
        torch.cuda.synchronize();inference_ms=(time.perf_counter()-inference_started)*1000
        probabilities=logits[0].float().softmax(-1)
        chosen=mapping[list(mapping)[int(probabilities.argmax())]]
        return chosen if chosen is not None else 0,dict(forward_calls=1,fallback_calls=int(chosen is None),
            abstained=chosen is None,packing_rejected=False,confidence=float(probabilities.max()),
            tokens=len(ids),inference_ms=inference_ms,selector_ms=(time.perf_counter()-started)*1000,
            options=options,truncation=truncation)


class BundleView:
    """Same source pool/budget with selector on/off; delegate all retrieval work."""
    def __init__(self,delegate,scope,selector=None):
        self.delegate,self.scope,self.selector=delegate,scope,selector
        self.config=replace(delegate.config,max_context_chars=6000)
        self.last={}

    def __getattr__(self,name):return getattr(self.delegate,name)

    def retrieve(self,question):
        from src.optimized_grag.pipeline import OptimizedRetrievedContext
        from src.optimized_grag.retrieval.types import SourceSnippet
        from src.helpers.evidence_format import source_evidence_block
        started=time.perf_counter()
        original=self.delegate.retrieve(question)
        allowed=None
        if self.scope=='full':
            pool=[SourceSnippet(id=r.document.id,text=r.document.text,score=r.score,capsule_id='dense',
                document_id=str(r.document.metadata.get('document_id') or r.document.id),chunk_id=r.document.id,
                metadata={k:r.document.metadata.get(k) for k in ('title','url')}) for r in original.vector_results[:8]]
            capsules=[]
        else:
            capsules=original.selected_capsules
            allowed={str(n.properties.get('source_chunk_id') or n.id)
                for c in capsules for n in c.capsule.nodes if n.properties.get('text')}
            pool=self.delegate.context_builder.rank_source_snippets(query=question,candidates=capsules,paths=[])[:8]
            assert all(s.id in allowed for s in pool),'A capsule candidate escaped selected source membership'
        bundles=[[pool[i] for i in ix] for ix in bundle_indices(len(pool))]
        usage=dict(forward_calls=0,fallback_calls=0,abstained=False)
        chosen=0
        if bundles and self.selector is not None:chosen,usage=self.selector.select(question,bundles)
        selected=bundles[chosen] if bundles else []
        if allowed is not None:assert all(s.id in allowed for s in selected)
        blocks=[];rendered=[];chars=0
        for snippet in selected:
            block=source_evidence_block(snippet.text,source=str(snippet.document_id or snippet.id),title=snippet.metadata.get('title'))
            if chars+len(block)+bool(blocks)>6000:continue
            blocks.append(block);rendered.append(snippet);chars+=len(block)+bool(blocks)
        self.last=dict(usage=usage,scope=self.scope,pool_size=len(pool),bundles=bundles,chosen=chosen,
            capsule_membership_checked=allowed is not None,rendered_source_ids=[s.id for s in rendered])
        return OptimizedRetrievedContext(question=question,selected_capsules=capsules,evidence_paths=[],
            source_snippets=rendered,context_text='\n'.join(blocks),seed_node_ids=original.seed_node_ids,
            details={**original.details,'transfer_task':'zero-shot source-bundle selection',
                'bundle_scope':self.scope,'bundle_pool_size':len(pool),'selected_bundle':chosen,
                'bundle_retrieval_ms':(time.perf_counter()-started)*1000,'selector_usage':usage})


def historical_ids():
    ids=set()
    for path in Path('D:/Coding/S7/grag-semantic-fix/reports').rglob('retrieval_records.jsonl'):
        with path.open(encoding='utf8') as handle:
            for line in handle:ids.add(json.loads(line)['sample_id'])
    return ids


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--dataset',choices=('2wiki','multihop_rag'),required=True)
    parser.add_argument('--questions',type=int,default=20)
    parser.add_argument('--wiki-rows',type=int,default=512)
    args=parser.parse_args();out=OUT/'document_transfer'/args.dataset;out.mkdir(parents=True,exist_ok=True)
    import torch
    import psutil
    from threadpoolctl import threadpool_limits
    from scripts import benchmark_framework as fw
    from src.adapters.datasets.wiki_multihop_qa import WikiMultiHopQAAdapter,WikiMultiHopQAConfig
    from src.adapters.datasets.multihop_rag import MultiHopRAGDatasetAdapter,MultiHopRAGDatasetConfig
    from src.adapters.datasets.sampling import stratified_sample
    from src.adapters.embedding import OllamaEmbeddingAdapter,OllamaEmbeddingConfig,local_embedding_cache_namespace
    from src.adapters.llm import OllamaLLM,OllamaLLMConfig
    from src.evaluation.framework_metrics import QueryCPUCounter
    from src.evaluation import evaluate_record
    from src.evaluation.runner import retrieval_record_from_output
    from src.optimized_grag.pipeline import OptimizedRetrievedContext
    torch.set_num_threads(4)
    selected=json.loads((OUT/'precision.json').read_text());best=selected['best_checkpoint']
    protocol=dict(dataset=args.dataset,questions=args.questions,wiki_rows=args.wiki_rows,
        checkpoint_sha256=hashlib.sha256((OUT/f'{best}_best.safetensors').read_bytes()).hexdigest(),
        checkpoint=best,precision=selected['recommended_float'],seed=SEED+201,
        task='Frozen MetaQA-path-finetuned Laya used zero-shot for SOURCE-BUNDLE choice; not a trained document predicate planner.',
        candidate_policy='top 8 retrieved chunks; four fixed 2-4-source bundles; extractive 14-token cues + up to 5 title tokens; fallback to first bundle',
        retraining=False,integer_quantization=False,common_generator=dict(model='qwen2:1.5b',temperature=0,seed=42,num_predict=512,num_ctx=8192,num_batch=128),
        scoring='Official labeled 2Wiki validation or repository MultiHop-RAG test partition; gold only after query execution.')
    for endpoint,key in [('version','ollama'),('tags','available_models')]:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/'+endpoint,timeout=15) as response:protocol[key]=json.load(response)
    write_json(out/'protocol.json',protocol)
    if args.dataset=='2wiki':
        bundle=WikiMultiHopQAAdapter(WikiMultiHopQAConfig(root=DATA.parent/'2WikiMultiHopQA',split='validation')).load(limit_documents=args.wiki_rows)
    else:bundle=MultiHopRAGDatasetAdapter(MultiHopRAGDatasetConfig(root=DATA.parent/'MultiHop-RAG',split='test')).load()
    excluded=historical_ids();eligible=[s for s in bundle.eval_samples if s.id not in excluded]
    samples=stratified_sample(eligible,args.questions,key=fw.sample_key,seed=SEED+201)
    assert len(samples)==args.questions,'Not enough fresh labeled questions in the fixed corpus pool'
    embedding=fw.MeasuredEmbedding(OllamaEmbeddingAdapter(OllamaEmbeddingConfig(model='nomic-embed-text',base_url='http://127.0.0.1:11434',keep_alive='30m',batch_size=64,options={'num_gpu':999},timeout_seconds=180)),
        cache_path=OUT/'document_transfer/embeddings.sqlite3',namespace=local_embedding_cache_namespace('nomic-embed-text'),model_name='nomic-embed-text',cache_queries=False,
        seed_cache='D:/Coding/S7/grag-semantic-fix/artifacts/cache/embeddings.sqlite3')
    llm=OllamaLLM(OllamaLLMConfig(model='qwen2:1.5b',base_url='http://127.0.0.1:11434',temperature=0,num_predict=512,keep_alive='30m',timeout_seconds=180,
        default_options={'num_gpu':999,'num_ctx':8192,'num_batch':128,'seed':42}))
    original_inputs=fw.load_inputs
    fw.load_inputs=lambda dataset,config:(bundle,{args.dataset:samples},fw.DATASETS[args.dataset]['normal_config'],'auto')
    model=None;selector=None
    try:
        from types import SimpleNamespace
        with threadpool_limits(limits=4),fw.prevent_sleep():
            _,_,base_cases,indexes,_=fw.build_cases(args.dataset,SimpleNamespace(phase='test',output=str(out)),embedding,llm,'capsule_balanced')
            baseline,framework=base_cases['baseline'],base_cases['framework']
            caps=fw.clone_pipeline(framework,config=replace(framework.config,retrieval_scope='capsules',dense_source_candidates=0,
                document_path_search=False,direct_seed_path_search=False,seed_expansion_depth=0))
            model,tok,_=load(ROOT/'artifacts/cache/laya_followup/base',training=False);restore(model,OUT/f'{best}_best.safetensors')
            if getattr(model,'followup_adapters',False):merge_adapters(model)
            dtype=torch.bfloat16 if selected['recommended_float']=='bf16' else torch.float16
            model.to(dtype=dtype).eval();torch.cuda.empty_cache();selector=BundleSelector(model,tok,dtype)
            cases=dict(baseline=baseline,framework=framework,
                full_bundles=BundleView(baseline,'full'),full_bundles_laya=BundleView(baseline,'full',selector),
                capsule_bundles=BundleView(caps,'capsules'),capsule_bundles_laya=BundleView(caps,'capsules',selector))
            for case in cases.values():case.retrieve('What do the sources say about the named people and locations?')
            llm.generate('Return only {"answers": []}',system_prompt='Answer using only the supplied evidence.')
            gc.collect();torch.cuda.empty_cache()
            write_json(out/'frozen_cases.json',dict(protocol=protocol,sample_ids=[s.id for s in samples],
                corpus_documents=len(bundle.documents),corpus_metadata=bundle.metadata,indexes=indexes,
                cases={n:asdict(c.config) for n,c in cases.items()},historical_id_overlap=0))
            with urllib.request.urlopen('http://127.0.0.1:11434/api/ps',timeout=15) as response:write_json(out/'model_residency.json',json.load(response))
            cpu=QueryCPUCounter();records=[];scope_checks=0;candidate_rows=[]
            with (out/'checkpoint.jsonl').open('w',encoding='utf8') as checkpoint:
                for i,sample in enumerate(samples):
                    names=list(cases);names=names[i%len(names):]+names[:i%len(names)]
                    for name in names:
                        case=cases[name];torch.cuda.reset_peak_memory_stats()
                        record=fw.measure(name,case,sample,'auto',embedding,llm,cpu)
                        last=case.last if isinstance(case,BundleView) else {}
                        usage=last.get('usage',{})
                        record.details.update(selector_usage=usage,
                            combined_model_time_proxy_seconds=record.details['model_service_seconds']+usage.get('inference_ms',0)/1000,
                            torch_peak_cuda_mib=torch.cuda.max_memory_allocated()/2**20,free_cuda_mib=torch.cuda.mem_get_info()[0]/2**20)
                        if last:
                            scope_checks+=bool(last['capsule_membership_checked'])
                            candidate_rows.append(dict(sample_id=sample.id,system=name,chosen=last['chosen'],
                                bundles=[[asdict(s) for s in b] for b in last['bundles']],rendered_source_ids=last['rendered_source_ids']))
                        records.append(record);checkpoint.write(json.dumps(record.to_dict())+'\n');checkpoint.flush()
                    print(json.dumps(dict(event='document_qa',dataset=args.dataset,completed=i+1,total=len(samples),free_host_mib=psutil.virtual_memory().available/2**20)),flush=True)
            # Annotation access is scoring-only, after all measured execution.
            lookup={s.id:s for s in samples};scored=[evaluate_record(lookup[r.sample_id],r) for r in records]
            fw.write_evaluation_report(out,records=records,rows=scored,run_config=protocol)
            summary={}
            for name in cases:
                rr=[r for r in records if r.system==name];ss=[r for r in scored if r['system']==name]
                summary[name]=fw.quality_summary(rr,ss)
                summary[name].update(selector_forwards=sum(r.details['selector_usage'].get('forward_calls',0) for r in rr),
                    selector_abstentions=sum(r.details['selector_usage'].get('abstained',False) for r in rr),
                    packing_rejections=sum(r.details['selector_usage'].get('packing_rejected',False) for r in rr),
                    combined_model_time_proxy_seconds=sum(r.details['combined_model_time_proxy_seconds'] for r in rr)/len(rr),
                    minimum_free_host_mib=min(min(r.details['available_ram_before'],r.details['available_ram_after']) for r in rr)/2**20)
            oracle=[]
            for row in candidate_rows:
                recalls=[]
                for bundle_data in row['bundles']:
                    from src.optimized_grag.retrieval.types import SourceSnippet
                    snippets=[SourceSnippet(**s) for s in bundle_data]
                    context=OptimizedRetrievedContext(question=lookup[row['sample_id']].question,selected_capsules=[],evidence_paths=[],
                        source_snippets=snippets,context_text='\n'.join(s.text for s in snippets),seed_node_ids=[])
                    rec=retrieval_record_from_output(system=row['system'],sample=lookup[row['sample_id']],output=context,latency_seconds=0)
                    recalls.append(evaluate_record(lookup[row['sample_id']],rec).get('supporting_evidence_recall'))
                numeric=[v for v in recalls if v is not None]
                oracle.append(dict(sample_id=row['sample_id'],system=row['system'],candidate_evidence_recall_max=max(numeric) if numeric else None,
                    chosen_evidence_recall=recalls[row['chosen']] if recalls else None))
            write_json(out/'summary.json',dict(dataset=args.dataset,conditions=summary,scope_checks=scope_checks,
                measured_rows=len(records),unique_questions=len(samples),low_memory_rows=sum(r.details['low_memory'] for r in records),
                unstable_cpu_rows=sum(not r.details['cpu_counter_stable'] for r in records),
                suspended_seconds=sum(r.details['system_suspend_seconds'] for r in records),
                no_semantic_predicates_invented=True,model_task_is_zero_shot_transfer=True))
            write_json(out/'candidate_oracle.json',oracle)
    finally:
        fw.load_inputs=original_inputs
        if selector is not None:selector.model=None
        if model is not None:del model
        gc.collect();torch.cuda.empty_cache()
        for name in ('qwen2:1.5b','nomic-embed-text'):
            req=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=json.dumps(dict(model=name,keep_alive=0)).encode(),headers={'Content-Type':'application/json'})
            try:
                with urllib.request.urlopen(req,timeout=30) as response:response.read()
            except Exception as error:print(f'unload: {error}',flush=True)
        print(json.dumps(dict(event='document_qa_unloaded',dataset=args.dataset)),flush=True)


if __name__=='__main__':main()
