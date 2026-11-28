"""Frozen mixed V1 selector, common-LLM matched QA; question-only candidates."""
from __future__ import annotations
import argparse
from collections import defaultdict, Counter
from dataclasses import asdict, replace
import gc
import hashlib
import json
from pathlib import Path
import random
import re
import time
import urllib.request

from laya_mixed_train import ROOT, OUT, DATA, SEED, batch, logits_for, restore
from laya_followup import load, merge_adapters, write_json
from build_combined_planner_dataset import INSTRUCTION, NONE, KB


def terms(s):
    return set(re.findall(r'\w+',s.casefold()))-{'the','a','an','is','was','in','of','to','and','which','what','who','did','do','does','for','by','with','on','that','are'}


def request_for(question,units,bundles):
    rng=random.Random(SEED+int(hashlib.sha256(question.encode()).hexdigest()[:8],16))
    order=list(range(len(units)));rng.shuffle(order)
    refs={i:f'P{10+j}' for j,i in enumerate(order)}
    state='Question: '+question+'\nEvidence:\n'+'\n'.join(
        refs[i]+' ['+units[i]['title']+']'+(' (published '+str(units[i]['published_at'])+')' if units[i].get('published_at') else '')+': '+units[i]['text'] for i in order)
    choices=list(range(len(bundles)))+[None];rng.shuffle(choices)
    mapping={f'o{100+j}':v for j,v in enumerate(choices)}
    criteria={k:'Use '+', '.join(sorted(refs[i] for i in bundles[v])) if v is not None else NONE for k,v in mapping.items()}
    return dict(state=state,questions={'evidence':dict(type='choice',instructions=INSTRUCTION,criteria=criteria)}),mapping


def pack_request(tok,request):
    from laya.common import build_sequence
    from laya.train import to_internal
    q=to_internal('evidence',request['questions']['evidence'])
    ids,markers,opts,trunc=build_sequence(tok,request['state'],q,2048,256,return_stats=True,return_truncation_stats=True)
    return ids,markers,opts,trunc


def fits(tok,question,units,bundles):
    if not bundles:return True
    r,_=request_for(question,units,bundles);ids,markers,opts,trunc=pack_request(tok,r)
    return not trunc['truncated'] and opts['options_distinct']==opts['options'] and opts['tokens_per_option'] is None and len(markers)==len(bundles)+1


class Selector:
    def __init__(self,model,tok):self.model,self.tok=model,tok
    def select(self,question,units,bundles):
        import torch
        from laya.train import items_from_rows,encode_item
        from laya.common import collate_items
        started=time.perf_counter();request,mapping=request_for(question,units,bundles)
        ids,markers,opts,trunc=pack_request(self.tok,request)
        assert not trunc['truncated'] and opts['tokens_per_option'] is None and opts['options_distinct']==opts['options']
        # Dummy uniform target is used ONLY to access SDK packing; never a label input.
        request['gold']={'evidence':{'probabilities':{k:1/len(mapping) for k in mapping}}}
        items,skipped=items_from_rows(self.tok,[request],2048,256);assert not skipped
        enc=encode_item(self.tok,items[0],2048,256);assert enc['ids']==ids
        b=collate_items([[enc]],self.tok.pad_token_id)
        torch.cuda.synchronize();t=time.perf_counter()
        with torch.inference_mode():z=logits_for(self.model,b)
        torch.cuda.synchronize();inference=time.perf_counter()-t
        probs=z[0].softmax(-1);choice=mapping[list(mapping)[int(probs.argmax())]]
        return (choice if choice is not None else 0),dict(forward_calls=1,fallback_calls=int(choice is None),abstained=choice is None,
            tokens=len(ids),inference_seconds=inference,selector_seconds=time.perf_counter()-started,confidence=float(probs.max()))


def document_candidates(question,snippets,tok):
    """Complete sentence units, lexical coverage plus distinct-source complements.

    No sentence is token-truncated. Entire low-ranked units that exceed packing
    are explicitly rejected. Alternatives vary the anchor source, then greedily
    cover remaining question terms with a bonus for a complementary source.
    """
    query=terms(question);ranked=[];seen=set()
    for s in snippets:
        title=str(s.metadata.get('title') or '')
        for sent in re.split(r'(?<=[.!?])\s+|\n+',s.text):
            sent=sent.strip()
            if len(sent)<12 or sent in seen:continue
            seen.add(sent);overlap=len(query&terms(sent+' '+title))
            ranked.append(dict(key=s.id+':'+hashlib.sha256(sent.encode()).hexdigest()[:12],title=title,text=sent,
                source_id=s.id,document_id=s.document_id or s.id,published_at=str(s.metadata.get('published_at') or ''),
                score=overlap+.1*s.score))
    ranked.sort(key=lambda u:(-u['score'],u['key']))
    units=[];rejected=0
    for u in ranked[:80]:
        if len(units)>=18:break
        trial=units+[u]
        # Conservative largest possible bundle avoids SDK option cap.
        probe=[list(range(min(10,len(trial))))]
        if fits(tok,question,trial,probe):units=trial
        else:rejected+=1
    def proposal(anchor):
        chosen=[anchor];covered=terms(units[anchor]['text']+' '+units[anchor]['title']);sources={units[anchor]['document_id']}
        for _ in range(min(7,len(units)-1)):
            remaining=[i for i in range(len(units)) if i not in chosen]
            if not remaining:break
            i=max(remaining,key=lambda i:(len((query-covered)&terms(units[i]['text']+' '+units[i]['title']))+
                .8*(units[i]['document_id'] not in sources)+.05*units[i]['score'],-i))
            chosen.append(i);covered|=terms(units[i]['text']+' '+units[i]['title']);sources.add(units[i]['document_id'])
        return chosen
    proposals=[]
    if units:
        # First proposal is the common deterministic no-selector choice.
        for anchor in range(min(5,len(units))):
            p=proposal(anchor)
            # Different evidence sizes permit the selector to reject surplus.
            for b in (p[:4],p):
                if sorted(b) not in [sorted(v) for v in proposals]:proposals.append(b)
                if len(proposals)==5:break
            if len(proposals)==5:break
    while proposals and not fits(tok,question,units,proposals):
        proposals.pop();rejected+=1
    return units,proposals,dict(packing_rejected_whole_units_or_bundles=rejected,ranked_sentences=len(ranked))


def native_candidates(question,kb,planner,tok,allowed):
    seed_match=re.search(r'\[([^]]+)\]',question)
    if not seed_match:return [],[],dict(packing_rejected_whole_units_or_bundles=0)
    seed=seed_match[1];plans,_=planner.candidates(question,seed,limit=13)
    units=[];bundles=[];known={};rejected=0;executed=0;facts_considered=0
    for plan in plans:
        executed+=1
        try:proof=kb.execute(seed,plan,allowed=allowed)
        except ValueError:rejected+=1;continue
        lines=sorted({i for witness in proof.values() for i in witness})
        facts_considered+=len(lines)
        if not lines:continue
        if len(lines)>12:rejected+=1;continue
        trial=list(units);trial_known=dict(known);bundle=[]
        for i in lines:
            if i not in trial_known:
                u=kb.unit(i);u.update(source_id=f'metaqa:kb:{i}',document_id=f'metaqa:kb:{i}')
                trial_known[i]=len(trial);trial.append(u)
            bundle.append(trial_known[i])
        if sorted(bundle) in [sorted(b) for b in bundles]:continue
        if fits(tok,question,trial,bundles+[bundle]):
            units,known=trial,trial_known;bundles.append(bundle)
        else:rejected+=1
        if len(bundles)>=5:break
    if allowed is not None:
        assert all(u['origin']['kb_line_zero_based'] in allowed for u in units)
    return units,bundles,dict(packing_rejected_whole_units_or_bundles=rejected,
        native_candidate_execution_calls=executed,native_candidate_fact_quotes_considered=facts_considered)


class BundleView:
    def __init__(self,delegate,scope,tok,selector=None,kb=None,planner=None):
        self.delegate,self.scope,self.tok,self.selector,self.kb,self.planner=delegate,scope,tok,selector,kb,planner
        self.config=replace(delegate.config,max_context_chars=6000);self.last={}
    def __getattr__(self,name):return getattr(self.delegate,name)
    def retrieve(self,question):
        from src.optimized_grag.pipeline import OptimizedRetrievedContext
        from src.optimized_grag.retrieval.types import SourceSnippet
        from src.helpers.evidence_format import source_evidence_block
        started=time.perf_counter();original=self.delegate.retrieve(question)
        capsules=getattr(original,'selected_capsules',[]);allowed=None;checks=False
        if self.kb:
            if self.scope=='capsules':
                allowed={int(e.properties['source_document_id'].rsplit(':',1)[1]) for c in capsules for e in c.capsule.edges}
                checks=True
            units,bundles,work=native_candidates(question,self.kb,self.planner,self.tok,allowed)
        else:
            if self.scope=='full':
                snippets=[SourceSnippet(id=r.document.id,text=r.document.text,score=r.score,capsule_id='dense',
                    document_id=str(r.document.metadata.get('document_id') or r.document.id),chunk_id=r.document.id,metadata=dict(r.document.metadata)) for r in original.vector_results]
            else:
                allowed={str(n.properties.get('source_chunk_id') or n.id) for c in capsules for n in c.capsule.nodes if n.properties.get('text')}
                snippets=self.delegate.context_builder.rank_source_snippets(query=question,candidates=capsules,paths=[])
                assert all(s.id in allowed for s in snippets);checks=True
            units,bundles,work=document_candidates(question,snippets,self.tok)
            if allowed is not None:assert all(u['source_id'] in allowed for u in units)
        usage=dict(forward_calls=0,fallback_calls=int(not bundles),abstained=not bundles,tokens=0)
        work.update(offered_bundles=len(bundles),offered_unique_units=len(units))
        chosen=0
        if bundles and self.selector:chosen,usage=self.selector.select(question,units,bundles)
        selected=[units[i] for i in bundles[chosen]] if bundles else []
        snippets=[SourceSnippet(id=u['source_id'],text=u['text'],score=float(u.get('score',0)),capsule_id=self.scope,
            document_id=u['document_id'],chunk_id=u['source_id'],metadata=dict(title=u['title'],published_at=u.get('published_at'),
                **(dict(zip(('subject','relation','object'),u['origin']['triple'])) if self.kb else {}))) for u in selected]
        blocks=[source_evidence_block(s.text,source=s.document_id,title=s.metadata['title']) for s in snippets]
        # Whole sentence/fact bundles have already passed 2048-token packing;
        # keep their complete context, without a separate character truncation.
        self.last=dict(usage=usage,units=units,bundles=bundles,chosen=chosen,scope=self.scope,
            capsule_membership_checked=checks,work=work,candidate_seconds=time.perf_counter()-started)
        return OptimizedRetrievedContext(question=question,selected_capsules=capsules,evidence_paths=[],source_snippets=snippets,
            context_text='\n'.join(blocks),seed_node_ids=original.seed_node_ids,details=dict(original.details,mixed_bundle=self.scope,selector_usage=usage))


def historical_ids():
    ids=set();questions=set()
    roots=[Path('D:/Coding/S7/grag-semantic-fix/reports'),Path('C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/t3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup/run')]
    for root in roots:
        for path in root.rglob('*.jsonl'):
            if path.name not in {'retrieval_records.jsonl','checkpoint.jsonl'}:continue
            with path.open(encoding='utf8') as f:
                for line in f:
                    r=json.loads(line)
                    if r.get('sample_id'):ids.add(r['sample_id'])
                    if r.get('question'):questions.add(' '.join(r['question'].lower().split()))
    with (DATA/'v1_provenance.jsonl').open(encoding='utf8') as f:
        for line in f:
            r=json.loads(line);ids.add(r['id']);questions.add(' '.join(r['question'].lower().split()))
    return ids,questions


def api(path,payload=None):
    req=urllib.request.Request('http://127.0.0.1:11434/api/'+path,
        data=json.dumps(payload).encode() if payload else None,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as r:return json.load(r)


def main(args):
    import torch
    import psutil
    from threadpoolctl import threadpool_limits
    from types import SimpleNamespace
    from scripts import benchmark_framework as fw
    from src.adapters.datasets.metaqa import MetaQADatasetAdapter,MetaQADatasetConfig
    from src.adapters.datasets.wiki_multihop_qa import WikiMultiHopQAAdapter,WikiMultiHopQAConfig
    from src.adapters.datasets.multihop_rag import MultiHopRAGDatasetAdapter,MultiHopRAGDatasetConfig
    from src.adapters.datasets.sampling import stratified_sample
    from src.adapters.embedding import OllamaEmbeddingAdapter,OllamaEmbeddingConfig,local_embedding_cache_namespace
    from src.adapters.llm import OllamaLLM,OllamaLLMConfig
    from src.evaluation.framework_metrics import QueryCPUCounter
    from src.evaluation import evaluate_record
    from src.evaluation.runner import retrieval_record_from_output
    from src.optimized_grag.pipeline import OptimizedRetrievedContext
    from src.optimized_grag.retrieval.types import SourceSnippet
    from laya_followup import NativeKB
    data=Path('D:/Coding/S7/Final - yr - multi sub/data/datasets');out=OUT/'qa'/args.dataset;out.mkdir(parents=True,exist_ok=True)
    selected=json.loads((OUT/'selected.json').read_text());assert hashlib.sha256(Path(selected['checkpoint']).read_bytes()).hexdigest()==selected['sha256']
    if args.resume:
        previous=json.loads((out/'protocol.json').read_text())
        assert previous['checkpoint']['sha256']==selected['sha256']
        assert previous['questions_per_group']==args.questions
    protocol=dict(dataset=args.dataset,seed=SEED+19,questions_per_group=args.questions,checkpoint=selected,precision='BF16',integer_quantization=False,
        runtime_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        generator=dict(model='qwen2:1.5b',temperature=0,num_predict=512,num_ctx=8192,num_batch=128,seed=42),
        candidate_policy='question-only native schema walks quoted as complete KB fact bundles; documents: whole lexical-ranked sentences + complementary-source greedy bundles; max5 bundles, full2048 tokens, none fallback to first',
        scope='MetaQA full native KB / 2Wiki fixed512 validation context rows / MultiHop all609 corpus docs',
        source_hashes=json.loads((DATA/'source_hashes.json').read_text()),ollama=api('version'),models=api('tags'))
    write_json(out/'protocol.json',protocol)
    excluded,excluded_q=historical_ids()
    def eligible(s):return s.id not in excluded and ' '.join(s.question.lower().split()) not in excluded_q
    groups={};kb=None;planner=None
    if args.dataset=='metaqa':
        bundle=None
        for hop in (1,2,3):
            loaded=MetaQADatasetAdapter(MetaQADatasetConfig(root=data/'metaqa',hop=f'{hop}-hop',split='test')).load()
            groups[f'metaqa_{hop}hop']=random.Random(SEED+19+hop).sample([s for s in loaded.eval_samples if eligible(s)],args.questions)
            if bundle is None:bundle=loaded
            else:del loaded
        contract='set'
        kbpath=sorted((data/'metaqa').rglob('kb.txt'))[0];kb=KB(kbpath);planner=NativeKB(kbpath,allow_repeated_relations=True)
    else:
        bundle=(WikiMultiHopQAAdapter(WikiMultiHopQAConfig(root=data/'2WikiMultiHopQA',split='validation')).load(limit_documents=512) if args.dataset=='2wiki' else
            MultiHopRAGDatasetAdapter(MultiHopRAGDatasetConfig(root=data/'MultiHop-RAG',split='test')).load())
        groups[args.dataset]=stratified_sample([s for s in bundle.eval_samples if eligible(s)],args.questions,key=fw.sample_key,seed=SEED+19)
        contract='auto'
    assert all(len(v)==args.questions for v in groups.values())
    embedding=fw.MeasuredEmbedding(OllamaEmbeddingAdapter(OllamaEmbeddingConfig(model='nomic-embed-text',base_url='http://127.0.0.1:11434',keep_alive='30m',batch_size=64,options={'num_gpu':999},timeout_seconds=180)),
        cache_path=OUT/'embeddings.sqlite3',namespace=local_embedding_cache_namespace('nomic-embed-text'),model_name='nomic-embed-text',cache_queries=False,
        seed_cache='D:/Coding/S7/grag-semantic-fix/artifacts/cache/embeddings.sqlite3')
    llm=OllamaLLM(OllamaLLMConfig(model='qwen2:1.5b',base_url='http://127.0.0.1:11434',temperature=0,num_predict=512,keep_alive='30m',timeout_seconds=180,
        default_options={'num_gpu':999,'num_ctx':8192,'num_batch':128,'seed':42}))
    original_inputs=fw.load_inputs
    fw.load_inputs=lambda dataset,config:(bundle,groups,fw.DATASETS['metaqa_1hop' if args.dataset=='metaqa' else args.dataset]['normal_config'],contract)
    model=None;selector=None
    try:
        torch.set_num_threads(4)
        with threadpool_limits(limits=4),fw.prevent_sleep():
            _,_,base_cases,indexes,_=fw.build_cases(args.dataset,SimpleNamespace(phase='test',output=str(out)),embedding,llm,'capsule_balanced')
            baseline=base_cases['baseline'];framework=base_cases['framework']
            caps=fw.clone_pipeline(framework,config=replace(framework.config,retrieval_scope='capsules',dense_source_candidates=0,document_path_search=False,direct_seed_path_search=False,seed_expansion_depth=0))
            model,tok,_=load(OUT/'base',training=False);restore(model,Path(selected['checkpoint']));merge_adapters(model);model.to(dtype=torch.bfloat16).eval()
            selector=Selector(model,tok)
            full_delegate=baseline
            cases=dict(baseline=baseline,full_no_selector=BundleView(full_delegate,'full',tok,kb=kb,planner=planner),
                full_laya=BundleView(full_delegate,'full',tok,selector,kb,planner),capsule_no_selector=BundleView(caps,'capsules',tok,kb=kb,planner=planner),
                capsule_laya=BundleView(caps,'capsules',tok,selector,kb,planner))
            samples=[s for v in groups.values() for s in v]
            warm_question='Who directed [Moontide]?' if kb else 'What evidence concerns technology companies and their products?'
            for _ in range(2):
                for case in cases.values():case.retrieve(warm_question)
            llm.generate('Return only {"answers": []}',system_prompt='Answer using only the supplied evidence.')
            gc.collect();torch.cuda.empty_cache();torch.cuda.synchronize()
            write_json(out/'frozen_cases.json',dict(sample_ids={g:[s.id for s in ss] for g,ss in groups.items()},questions={s.id:s.question for s in samples},
                question_type_counts={g:Counter(fw.sample_key(s) for s in ss) for g,ss in groups.items()},
                null_ids=[s.id for s in samples if 'null' in fw.sample_key(s).lower()],
                corpus_documents=len(bundle.documents),corpus_metadata=bundle.metadata,indexes=indexes,configs={n:asdict(c.config) for n,c in cases.items()},
                historical_and_v1_id_overlap=0,models=api('ps')))
            cpu=QueryCPUCounter();records=[];candidates=[]
            if args.resume:
                from src.evaluation.core import RetrievalRecord
                records=[RetrievalRecord.from_dict(json.loads(s)) for s in (out/'checkpoint.jsonl').read_text(encoding='utf8').splitlines()]
                candidates=[json.loads(s) for s in (out/'candidates.jsonl').read_text(encoding='utf8').splitlines()]
            completed={(r.sample_id,r.system) for r in records}
            mode='a' if args.resume else 'w'
            with (out/'checkpoint.jsonl').open(mode,encoding='utf8') as checkpoint, (out/'candidates.jsonl').open(mode,encoding='utf8') as candfile:
                for i,sample in enumerate(samples):
                    names=list(cases);names=names[i%len(names):]+names[:i%len(names)]
                    for name in names:
                        if (sample.id,name) in completed:continue
                        case=cases[name];torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize()
                        rec=fw.measure(name,case,sample,contract,embedding,llm,cpu)
                        last=case.last if isinstance(case,BundleView) else {};usage=last.get('usage',{})
                        rec.details.update(selector_usage=usage,torch_peak_cuda_mib=torch.cuda.max_memory_allocated()/2**20,free_cuda_mib=torch.cuda.mem_get_info()[0]/2**20,
                            combined_model_time_proxy_seconds=rec.details['model_service_seconds']+usage.get('inference_seconds',0),
                            capsule_membership_checked=last.get('capsule_membership_checked',False),candidate_work=last.get('work',{}))
                        if last:
                            row=dict(sample_id=sample.id,system=name,**last);candidates.append(row);candfile.write(json.dumps(row)+'\n');candfile.flush()
                        records.append(rec);checkpoint.write(json.dumps(rec.to_dict())+'\n');checkpoint.flush()
                    print(json.dumps(dict(event='mixed_qa',dataset=args.dataset,completed=i+1,total=len(samples),free_host_mib=psutil.virtual_memory().available/2**20)),flush=True)
            # First annotation use: all common-LLM answers have finished.
            lookup={s.id:s for s in samples};scored=[evaluate_record(lookup[r.sample_id],r) for r in records]
            fw.write_evaluation_report(out,records=records,rows=scored,run_config=protocol)
            oracle=[]
            qtypes={}
            if kb:
                for hop in (1,2,3):
                    from src.adapters.datasets.metaqa import _find_metaqa_file
                    from src.adapters.datasets.metaqa_schema import directed_relations
                    path=_find_metaqa_file(data/'metaqa',f'{hop}-hop','qa_test_qtype.txt')
                    qtypes[hop]=path.read_text(encoding='utf8').splitlines()
            for row in candidates:
                sample=lookup[row['sample_id']];values=[]
                for b in row['bundles']:
                    units=[row['units'][i] for i in b]
                    if kb:
                        hop=int(sample.metadata['hop'][0]);idx=int(sample.id.rsplit(':',1)[1]);plan=tuple((r.lower(),d) for r,d in directed_relations(qtypes[hop][idx]))
                        seed=re.search(r'\[([^]]+)\]',sample.question)[1]
                        try:answer=kb.execute(seed,plan,allowed={u['origin']['kb_line_zero_based'] for u in units})
                        except ValueError:answer={}
                        values.append(float({a.casefold() for a in answer}=={a.casefold() for a in sample.answers}))
                    else:
                        snippets=[SourceSnippet(id=u['source_id'],text=u['text'],score=0,capsule_id='score',document_id=u['document_id'],metadata={'title':u['title']}) for u in units]
                        ctx=OptimizedRetrievedContext(question=sample.question,selected_capsules=[],evidence_paths=[],source_snippets=snippets,context_text='\n'.join(s.text for s in snippets),seed_node_ids=[])
                        rec=retrieval_record_from_output(system=row['system'],sample=sample,output=ctx,latency_seconds=0)
                        values.append(evaluate_record(sample,rec).get('supporting_evidence_recall'))
                numeric=[v for v in values if v is not None]
                oracle.append(dict(sample_id=sample.id,system=row['system'],best_support_recall=max(numeric) if numeric else None,
                    complete_support_available=any(v==1 for v in numeric) if numeric else None,
                    chosen_support_recall=values[row['chosen']] if values else None))
            summary={}
            for group,ss in groups.items():
                ids={s.id for s in ss};summary[group]={}
                for name in cases:
                    rr=[r for r in records if r.system==name and r.sample_id in ids];sr=[r for r in scored if r['system']==name and r['sample_id'] in ids]
                    m=fw.quality_summary(rr,sr)
                    m.update(total_mean_seconds=sum(r.latency_seconds for r in rr)/len(rr),
                        selector_calls=sum(r.details['selector_usage'].get('forward_calls',0) for r in rr),
                        selector_abstentions=sum(r.details['selector_usage'].get('abstained',0) for r in rr),
                        mean_selector_tokens=sum(r.details['selector_usage'].get('tokens',0) for r in rr)/len(rr),
                        mean_combined_model_time_proxy_seconds=sum(r.details['combined_model_time_proxy_seconds'] for r in rr)/len(rr),
                        low_memory_rows=sum(r.details['low_memory'] for r in rr),minimum_free_host_mib=min(min(r.details['available_ram_before'],r.details['available_ram_after']) for r in rr)/2**20,
                        minimum_free_cuda_mib=min(r.details['free_cuda_mib'] for r in rr),capsule_checks=sum(r.details['capsule_membership_checked'] for r in rr))
                    summary[group][name]=m
            write_json(out/'summary.json',dict(groups=summary,measured_rows=len(records),unique_questions=len(samples),oracle=oracle))
            print(json.dumps(dict(event='qa_finished',dataset=args.dataset,measured_rows=len(records))),flush=True)
    finally:
        fw.load_inputs=original_inputs
        if selector:selector.model=None
        if model is not None:del model
        gc.collect();torch.cuda.empty_cache()
        for name in ('qwen2:1.5b','nomic-embed-text'):
            try:api('generate',dict(model=name,keep_alive=0))
            except Exception as e:print('unload:',str(e),flush=True)
        write_json(out/'cleanup.json',dict(cuda_allocated_mib=torch.cuda.memory_allocated()/2**20,ollama=api('ps')))


if __name__=='__main__':
    ap=argparse.ArgumentParser(__doc__);ap.add_argument('--dataset',choices=('metaqa','2wiki','multihop_rag'),required=True)
    ap.add_argument('--questions',type=int,default=20)
    ap.add_argument('--resume',action='store_true',help='Keep completed timed answers and continue missing rows with the same checkpoint/config.')
    main(ap.parse_args())
