"""Official Microsoft Local Search over MetaQA's supported BYOG input.

Run in .venv-msgraphrag. Index construction is offline. No final answer LLM
is called by the query benchmark. The official retrieval code is unmodified.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import re
import time
from types import SimpleNamespace
import urllib.request
import urllib.error

ROOT=Path(__file__).resolve().parents[1]


def api(route,payload):
    request=urllib.request.Request('http://127.0.0.1:11434/api/'+route,
        data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=180) as response:return json.load(response)


def save(path,value):path.write_text(json.dumps(value,indent=2),encoding='utf8')


def gemini_report(model,prompt,schema,key):
    request=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent',
        data=json.dumps(dict(contents=[dict(parts=[dict(text=prompt)])],generationConfig=dict(temperature=0,maxOutputTokens=8192,responseMimeType='application/json',responseJsonSchema=schema))).encode(),
        headers={'Content-Type':'application/json','x-goog-api-key':key})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request,timeout=180) as response:return json.load(response)
        except urllib.error.HTTPError as error:
            detail=error.read().decode('utf8',errors='replace').replace(key,'[redacted]')
            if error.code not in (429,500,502,503,504) or attempt==4:
                raise RuntimeError(f'Gemini HTTP {error.code}: {detail[:1000]}') from None
            print(json.dumps(dict(event='gemini_retry',http_status=error.code,attempt=attempt+1)),flush=True)
            time.sleep(min(30,2**(attempt+1)))


class OllamaEmbedder:
    def embedding(self,*,input):
        response=api('embed',dict(model='nomic-embed-text',input=['search_query: '+t for t in input],keep_alive='30m'))
        return SimpleNamespace(first_embedding=response['embeddings'][0])


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/cache/microsoft_graphrag')
    parser.add_argument('--stage',choices=['communities','embeddings','reports','query','tokens','all'],default='all')
    parser.add_argument('--per-hop',type=int,default=10)
    parser.add_argument('--report-model',default='gemini-3.5-flash-lite')
    parser.add_argument('--gemini-key-file',type=Path,help='Private key file from secure input; never saved in results')
    parser.add_argument('--max-reports',type=int,default=None,help='Index-only smoke check; omitted for complete indexing')
    args=parser.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
    os.environ['TIKTOKEN_CACHE_DIR']=str(out/'tokenizer_cache')
    import pandas as pd
    import numpy as np
    from graphrag.query.structured_search.local_search.mixed_context import LocalSearchMixedContext
    from graphrag.index.operations.cluster_graph import cluster_graph
    from graphrag_vectors.lancedb import LanceDBVectorStore
    from graphrag_vectors import VectorStoreDocument
    from graphrag.data_model.entity import Entity
    from graphrag.data_model.relationship import Relationship
    from graphrag.data_model.text_unit import TextUnit
    from graphrag.data_model.community_report import CommunityReport
    entities=pd.read_parquet(out/'entities.parquet')
    relationships=pd.read_parquet(out/'relationships.parquet')
    units=pd.read_parquet(out/'text_units.parquet')
    if args.stage=='tokens':
        from graphrag.tokenizer.get_tokenizer import get_tokenizer
        tokenizer=get_tokenizer()
        save(out/'fact_tokens.json',dict(header_tokens=tokenizer.num_tokens('-----Sources-----\nid|text\n'),
            counts=[tokenizer.num_tokens(str(r.human_readable_id)+'|'+r.text+'\n') for r in units.itertuples()],
            tokenizer=type(tokenizer).__name__,budget=12000))
        return
    stages=['communities','embeddings','reports','query'] if args.stage=='all' else [args.stage]
    if 'communities' in stages:
        started=time.perf_counter()
        groups=cluster_graph(relationships,max_cluster_size=10,use_lcc=False,seed=42)
        top=[dict(level=level,id=str(cid),parent=parent,nodes=members) for level,cid,parent,members in groups if level==0]
        save(out/'communities.json',dict(groups=top,seconds=time.perf_counter()-started,
            scope='Official hierarchical Leiden; query community level0, not every hierarchy level'))
        print(json.dumps(dict(event='communities',count=len(top))),flush=True)
    if 'embeddings' in stages:
        directory=out/'embedding_batches';directory.mkdir(exist_ok=True)
        for start in range(0,len(entities),128):
            path=directory/f'{start}.npy'
            if not path.exists():
                texts=['search_document: '+s for s in entities.iloc[start:start+128]['description']]
                result=api('embed',dict(model='nomic-embed-text',input=texts,keep_alive='30m'))
                np.save(path,np.asarray(result['embeddings'],dtype=np.float32))
            if start%1024==0:print(json.dumps(dict(event='embeddings',completed=start,total=len(entities))),flush=True)
        store=LanceDBVectorStore(db_uri=str(out/'lancedb'),index_name='entity_description',vector_size=768)
        store.connect()
        if not hasattr(store,'document_collection'):
            store.create_index()
            for start in range(0,len(entities),128):
                vectors=np.load(directory/f'{start}.npy')
                docs=[VectorStoreDocument(id=row.id,vector=v.tolist()) for row,v in zip(entities.iloc[start:start+128].itertuples(),vectors)]
                store.load_documents(docs)
        if store.count()!=len(entities):raise ValueError(f'Incomplete vector store: {store.count()} / {len(entities)}')
        save(out/'embedding_manifest.json',dict(count=len(entities),model='nomic-embed-text',vector_size=768,
            descriptions_sha256=hashlib.sha256(json.dumps(entities.description.tolist()).encode()).hexdigest()))
    if 'reports' in stages:
        from graphrag.prompts.index.community_report import COMMUNITY_REPORT_PROMPT
        from graphrag.index.operations.summarize_communities.community_reports_extractor import CommunityReportResponse
        from graphrag.index.operations.summarize_communities.graph_context.sort_context import sort_context
        from graphrag.tokenizer.get_tokenizer import get_tokenizer
        tokenizer=get_tokenizer()
        groups=json.loads((out/'communities.json').read_text())['groups']
        directory=out/'reports';directory.mkdir(exist_ok=True)
        gemini_key=args.gemini_key_file.read_text().strip() if args.gemini_key_file else os.environ.get('GEMINI_API_KEY')
        if args.report_model.startswith('gemini-') and not gemini_key:raise ValueError('Missing Gemini key; supply a private --gemini-key-file or GEMINI_API_KEY')
        for i,group in enumerate(groups[:args.max_reports]):
            path=directory/f"{group['id']}.json"
            if path.exists():continue
            members=set(group['nodes'])
            selected=entities[entities.title.isin(members)].sort_values('degree',ascending=False)
            rels=relationships[relationships.source.isin(members)&relationships.target.isin(members)].sort_values('rank',ascending=False)
            edges=rels[['human_readable_id','source','target','description','rank']].rename(columns={'rank':'combined_degree'}).to_dict('records')
            local_context=[dict(title=r.title,node_details=dict(human_readable_id=r.human_readable_id,title=r.title,description=r.description),edge_details=edges if j==0 else []) for j,r in enumerate(selected.itertuples())]
            source=sort_context(local_context,tokenizer,max_context_tokens=8000)
            prompt=COMMUNITY_REPORT_PROMPT.format(input_text=source,max_report_length=600)
            started=time.perf_counter()
            if args.report_model.startswith('gemini-'):
                result=gemini_report(args.report_model,prompt,CommunityReportResponse.model_json_schema(),gemini_key)
                candidate=result['candidates'][0]
                if candidate.get('finishReason')!='STOP':raise ValueError(f'Incomplete Gemini report: {candidate.get("finishReason")}')
                content=''.join(part.get('text','') for part in candidate['content']['parts'] if not part.get('thought'))
                usage=result.get('usageMetadata',{})
            else:
                result=api('generate',dict(model=args.report_model,prompt=prompt,stream=False,think=False,format=CommunityReportResponse.model_json_schema(),keep_alive='30m',options=dict(temperature=0,seed=42,num_predict=3072,num_ctx=16384)))
                content=result['response'];usage={k:result[k] for k in ('prompt_eval_count','eval_count','done_reason') if k in result}
                if result.get('done_reason')=='length':raise ValueError(f'Truncated community report {group["id"]}')
            report=CommunityReportResponse.model_validate_json(content).model_dump()
            mentioned=[name for name in members if name.casefold() in json.dumps(report,ensure_ascii=False).casefold()]
            if not mentioned or 'Verdant Oasis Plaza' in json.dumps(report):raise ValueError(f'Ungrounded/example-copy community report {group["id"]}')
            save(path,dict(report=report,model=args.report_model,seconds=time.perf_counter()-started,source_sha256=hashlib.sha256(source.encode()).hexdigest(),input_tokens=tokenizer.num_tokens(source),mentioned_members=mentioned,usage=usage))
            print(json.dumps(dict(event='report',completed=i+1,total=len(groups))),flush=True)
    if 'query' not in stages:return
    groups=json.loads((out/'communities.json').read_text())['groups']
    membership=defaultdict(list);reports=[]
    for group in groups:
        for name in group['nodes']:membership[name].append(group['id'])
        report=json.loads((out/'reports'/f"{group['id']}.json").read_text())['report']
        content=report['summary']+'\n'+'\n'.join(str(f.get('summary',''))+'\n'+str(f.get('explanation','')) for f in report.get('findings',[]))
        reports.append(CommunityReport(id=group['id'],short_id=group['id'],title=report['title'],community_id=group['id'],summary=report['summary'],full_content=content,rank=float(report.get('rating',1))))
    entity_models=[Entity(id=r.id,short_id=str(r.human_readable_id),title=r.title,type=r.type,description=r.description,text_unit_ids=list(r.text_unit_ids),rank=int(r.degree),community_ids=membership[r.title]) for r in entities.itertuples()]
    rel_models=[Relationship(id=r.id,short_id=str(r.human_readable_id),source=r.source,target=r.target,description=r.description,weight=float(r.weight),rank=int(r.rank),text_unit_ids=list(r.text_unit_ids)) for r in relationships.itertuples()]
    text_models=[TextUnit(id=r.id,short_id=str(r.human_readable_id),text=r.text,entity_ids=list(r.entity_ids),relationship_ids=list(r.relationship_ids)) for r in units.itertuples()]
    store=LanceDBVectorStore(db_uri=str(out/'lancedb'),index_name='entity_description',vector_size=768);store.connect()
    builder=LocalSearchMixedContext(entities=entity_models,relationships=rel_models,text_units=text_models,
        community_reports=reports,entity_text_embeddings=store,text_embedder=OllamaEmbedder())
    from graphrag.config.defaults import graphrag_config_defaults
    defaults=graphrag_config_defaults.local_search
    parameters=dict(max_context_tokens=defaults.max_context_tokens,text_unit_prop=defaults.text_unit_prop,
        community_prop=defaults.community_prop,top_k_mapped_entities=defaults.top_k_entities,top_k_relationships=defaults.top_k_relationships)
    samples=json.loads((out/'samples.json').read_text())
    samples=[s for hop in (1,2,3) for s in [r for r in samples if r['hop']==hop][:args.per_hop]]
    entity_facts={}
    by_unit=units.set_index('id')
    for entity in entities.itertuples():
        entity_facts[str(entity.human_readable_id)]=[int(by_unit.loc[t].human_readable_id) for t in entity.text_unit_ids[:4] if by_unit.loc[t].text in entity.description]
    protocol=dict(package=importlib.metadata.version('graphrag'),search='Official LocalSearchMixedContext; LanceDB',
        implementation_sha256=hashlib.sha256(Path(inspect.getfile(LocalSearchMixedContext)).read_bytes()).hexdigest(),
        parameters=parameters,community_level=0,sample_ids=[s['id'] for s in samples],
        indexing='Microsoft supported BYOG with full shared native KB; factual descriptions and official Leiden seed42/use_lccFalse; level0 reports generated with official context sorter/prompt/schema and '+args.report_model+', max600 words vs default2000',
        timing='Fresh query Nomic embedding + LanceDB entity matching + unmodified local context assembly; final answer LLM and indexing excluded')
    save(out/'query_protocol.json',protocol)
    builder.build_context('What information concerns Moontide?',**parameters)
    rows=[]
    with (out/'query_records.jsonl').open('w',encoding='utf8') as handle:
        for sample_i,sample in enumerate(samples):
            for anchored in ((False,True) if sample_i%2==0 else (True,False)):
                included=re.findall(r'\[([^]]+)\]',sample['question']) if anchored else []
                start=time.perf_counter();result=builder.build_context(sample['question'],include_entity_names=included,**parameters)
                elapsed=(time.perf_counter()-start)*1000
                allowed=set()
                for key in ('relationships','sources'):
                    frame=result.context_records.get(key)
                    if frame is not None and not frame.empty:
                        for value in frame['id']:
                            try:allowed.add(int(value))
                            except (ValueError,TypeError):raise ValueError(f'Invalid evidence id {value!r}')
                frame=result.context_records.get('entities')
                if frame is not None and not frame.empty:
                    for value in frame['id']:allowed.update(entity_facts[str(value)])
                context=result.context_chunks if isinstance(result.context_chunks,str) else '\n'.join(result.context_chunks)
                row=dict(id=sample['id'],hop=sample['hop'],anchored=anchored,retrieval_ms=elapsed,context=context,
                    allowed_fact_indexes=sorted(allowed),context_tokens=builder.tokenizer.num_tokens(context),returned_rows={k:len(v) for k,v in result.context_records.items()})
                handle.write(json.dumps(row)+'\n');handle.flush();rows.append(row)
            print(json.dumps(dict(event='query',completed=len(rows)//2,total=len(samples))),flush=True)
    save(out/'query_results.json',dict(protocol=protocol,rows=rows))


if __name__=='__main__':main()
