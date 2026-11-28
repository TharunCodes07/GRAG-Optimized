"""Small factual schema-diversity supplement from 2Wiki TRAIN evidence triples.

These are generated walk decisions over annotated TRAIN facts, not answers to
2Wiki benchmark questions. No validation/test split is opened. Historical
evaluation IDs are excluded. No co-occurrence link is relabeled as a fact.
"""
from __future__ import annotations
import argparse
import json
import hashlib
from pathlib import Path
import random
import re

from laya_followup import ROOT,OUT,DATA,SEED,NativeKB,make_request,write_json
from laya_path_pilot import describe,HELD_COMPOSITIONS


def normalized(text):return ' '.join(re.findall(r'\w+',str(text).casefold()))


def main():
    from datasets import load_from_disk
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--source',type=Path,default=DATA.parent/'2WikiMultiHopQA/train')
    parser.add_argument('--out',type=Path,default=OUT)
    args=parser.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    assert args.source.name=='train','Only an explicit TRAIN split is accepted.'
    data=load_from_disk(str(args.source))
    excluded=set()
    reports=Path('D:/Coding/S7/grag-semantic-fix/reports')
    for path in reports.rglob('retrieval_records.jsonl'):
        with path.open(encoding='utf8') as f:
            for line in f:excluded.add(json.loads(line)['sample_id'])
    rng=random.Random(SEED+71)
    indices=rng.sample(range(len(data)),2000)
    groups={'wiki_train':[],'wiki_validation':[]};provenance=[]
    for index in indices:
        row=data[index]
        identity=str(row.get('id') or index)
        if identity in excluded:continue
        context=row.get('context') or {}
        text=' '.join(context.get('title',[]))+' '+' '.join(s for ss in context.get('sentences',[]) for s in ss)
        triples=[]
        for evidence_index,triple in enumerate(row.get('evidences') or []):
            if len(triple)!=3:continue
            a,r,b=triple
            if not all((a,r,b)) or any('|' in str(x) or '\n' in str(x) for x in triple):continue
            # The explicit annotation supplies the predicate; both named
            # endpoints must also be present in this row's source context.
            if normalized(a) not in normalized(text) or normalized(b) not in normalized(text):continue
            rel='_'.join(normalized(r).split())
            if not rel:continue
            triples.append((str(a),rel,str(b),evidence_index))
        if len(triples)<2:continue
        schema={r:('entity','entity',f'entities reached by {r.replace("_"," ")}',f'entities reached by inverse {r.replace("_"," ")}') for a,r,b,i in triples}
        folder=out/'wiki_train_facts';folder.mkdir(parents=True,exist_ok=True)
        kbpath=folder/f'{index}.txt'
        kbpath.write_text(''.join(f'{a}|{r}|{b}\n' for a,r,b,i in triples),encoding='utf8')
        kb=NativeKB(kbpath,schema,allow_repeated_relations=True)
        seed=rng.choice(kb.names);node=seed;plan=[];sources=[]
        for depth in range(rng.choice((1,2,3))):
            steps=[(step,target,line) for step,edges in kb.adj[node].items() for target,line in edges if line not in sources]
            if not steps:break
            step,node,line=rng.choice(steps);plan.append(step);sources.append(line)
        plan=tuple(plan)
        if not plan:continue
        if any(plan[j:j+2] in HELD_COMPOSITIONS for j in range(len(plan)-1)):continue
        question=f'From [{seed}], traverse {describe(plan,schema)}. Which final entities are reached?'
        candidates,counts=kb.candidates(question,seed,limit=13)
        target,_=kb.execute(seed,plan)
        if not target:continue
        valid=[p for p in candidates if kb.execute(seed,p)[0]==target]
        if plan in candidates and plan not in valid:valid.append(plan)
        group='wiki_train' if len(groups['wiki_train'])<96 else 'wiki_validation'
        before_recall=plan in candidates
        omitted=bool(valid) and len(groups[group])%7==0
        if omitted:candidates=[p for p in candidates if p not in valid];valid=[]
        request,mapping=make_request(question.replace(f'[{seed}]','[entity]'),candidates,rng,schema)
        labels=[k for k,p in mapping.items() if p in valid] if valid else [k for k,p in mapping.items() if p is None]
        request['gold']={'path':{'probabilities':{k:float(k in labels)/len(labels) for k in mapping}}}
        request['metadata']=dict(id=identity,source_split='2Wiki official TRAIN',row_index=index,
            valid_labels=labels,candidate_map=mapping,plan=plan,seed=seed,
            annotation_evidence_indices=[triples[i][3] for i in sources],source_kb_lines_zero_based=sources,
            kb_sha256=kb.sha256,source_context_sha256=hashlib.sha256(text.encode()).hexdigest(),
            candidate_recall=before_recall,deliberate_omission=omitted,**counts)
        groups[group].append(request)
        provenance.append(dict(id=identity,row_index=index,triples=triples,source_context_sha256=hashlib.sha256(text.encode()).hexdigest()))
        if len(groups['wiki_validation'])==32:break
    assert {k:len(v) for k,v in groups.items()}=={'wiki_train':96,'wiki_validation':32}
    assert not {r['metadata']['id'] for r in groups['wiki_train']} & {r['metadata']['id'] for r in groups['wiki_validation']}
    for group,rows in groups.items():
        (out/f'{group}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    write_json(out/'wiki_train_provenance.json',provenance)
    write_json(out/'wiki_train_manifest.json',dict(source=str(args.source),
        counts={g:len(r) for g,r in groups.items()},excluded_historical_evaluation_ids=len(excluded),
        train_validation_row_overlap=0,
        relation_count=len({t[1] for p in provenance for t in p['triples']}),
        training_relations=sorted({t[1] for p in provenance if p['id'] in {r['metadata']['id'] for r in groups['wiki_train']} for t in p['triples']}),
        validation_relations=sorted({t[1] for p in provenance if p['id'] in {r['metadata']['id'] for r in groups['wiki_validation']} for t in p['triples']}),
        boundary='Generated typed walk decisions from source-grounded TRAIN annotations, NOT 2Wiki QA evaluation or unseen-domain proof. Entity/relation names can overlap across row-disjoint groups.'))
    print(json.dumps(dict(event='wiki_train_supplement',counts={g:len(r) for g,r in groups.items()})),flush=True)


if __name__=='__main__':main()
