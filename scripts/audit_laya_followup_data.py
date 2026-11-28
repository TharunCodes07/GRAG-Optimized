"""Reproduce source/split/label checks and flag data-distribution limitations."""
from __future__ import annotations
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path

from laya_followup import OUT,DATA,SEED,read_rows,seed_of,write_json
from laya_path_pilot import HELD_COMPOSITIONS


def main():
    from src.adapters.datasets.metaqa import _find_metaqa_file
    from src.adapters.datasets.metaqa_schema import directed_relations
    groups={g:read_rows(OUT/f'{g}.jsonl') for g in ('train','validation','template','composition','natural_dev')}
    sources={};type_paths={}
    for rows in groups.values():
        for row in rows:
            meta=row['metadata'];source=Path(meta['source'])
            if source not in sources:sources[source]=source.read_text(encoding='utf8').splitlines()
            question,answers=sources[source][meta['line']].split('\t',1)
            assert question==meta['original_question'] and answers.split('|')==meta['answers']
            assert seed_of(question)==meta['seed']
            hop=meta['id'].split(':')[1];split='dev' if ':dev:' in meta['id'] else 'train'
            if (hop,split) not in type_paths:type_paths[hop,split]=_find_metaqa_file(DATA,hop,f'qa_{split}_qtype.txt')
            types=type_paths[hop,split]
            if types not in sources:sources[types]=types.read_text(encoding='utf8').splitlines()
            plan=tuple((r.lower(),d) for r,d in directed_relations(sources[types][meta['line']]))
            assert plan==tuple(tuple(s) for s in meta['plan'])
            assert list(row['questions']['path']['criteria'])==list(meta['candidate_map'])
            probabilities=row['gold']['path']['probabilities']
            assert abs(sum(probabilities.values())-1)<1e-7 and all(v>=0 for v in probabilities.values())
            if meta.get('deliberate_omission'):
                assert any(meta['candidate_map'][k] is None for k in meta['valid_labels'])
            elif plan in [tuple(tuple(s) for s in p) for p in meta['candidate_map'].values() if p]:
                assert next(k for k,p in meta['candidate_map'].items() if p and tuple(tuple(s) for s in p)==plan) in meta['valid_labels']
    train=groups['train']
    assert all(':train:' in r['metadata']['id'] for r in train)
    assert not {r['metadata']['seed'] for r in train}&{r['metadata']['seed'] for r in groups['validation']}
    assert not {r['state'] for r in train}&{r['state'] for r in groups['template']}
    for row in train:
        plan=tuple(tuple(s) for s in row['metadata']['plan'])
        assert not any(plan[i:i+2] in HELD_COMPOSITIONS for i in range(len(plan)-1))
    visible=defaultdict(list)
    for row in train:visible[(row['state'],tuple(sorted(row['questions']['path']['criteria'].values())))].append(row)
    conflicts=0
    for rows in visible.values():
        labels={str(r['metadata']['plan']) if r['metadata']['canonical_plan_present'] and not r['metadata'].get('deliberate_omission') else 'none' for r in rows}
        conflicts+=len(labels)>1
    def none_fraction(rows):return sum(any(r['metadata']['candidate_map'][k] is None for k in r['metadata']['valid_labels']) for r in rows)/len(rows)
    result=dict(native_rows_checked=sum(map(len,groups.values())),train_seed_validation_overlap=0,
        train_exact_template_holdout_overlap=0,canonical_label_conflicts=conflicts,
        unique_meaningful_training_inputs=len(visible),training_rows=len(train),
        multi_positive_training_rows=sum(sum(v>0 for v in r['gold']['path']['probabilities'].values())>1 for r in train),
        train_none_fraction=none_fraction(train),natural_dev_none_fraction=none_fraction(groups['natural_dev']),
        limitation='Repeated masked inputs and an abstention-heavy training intervention remain; these are reported, not mistaken for extra independent natural wording.')
    if (OUT/'wiki_train_provenance.json').exists():
        from datasets import load_from_disk
        from laya_followup_wiki_train import normalized
        data=load_from_disk(str(DATA.parent/'2WikiMultiHopQA/train'))
        checked=0
        for row in read_rows(OUT/'wiki_train.jsonl')+read_rows(OUT/'wiki_validation.jsonl'):
            meta=row['metadata'];original=data[meta['row_index']]
            context=original['context']
            text=' '.join(context.get('title',[]))+' '+' '.join(s for ss in context.get('sentences',[]) for s in ss)
            assert hashlib.sha256(text.encode()).hexdigest()==meta['source_context_sha256']
            node=meta['seed'];used=set()
            for (rel,direction),evidence_id in zip(meta['plan'],meta['annotation_evidence_indices'],strict=True):
                a,r,b=original['evidences'][evidence_id]
                assert '_'.join(normalized(r).split())==rel and evidence_id not in used
                source,target=(a,b) if direction=='out' else (b,a)
                assert node==source
                assert normalized(a) in normalized(text) and normalized(b) in normalized(text)
                node=target;used.add(evidence_id)
            checked+=1
        result['wiki_source_grounded_train_rows_checked']=checked
    write_json(OUT/'data_audit.json',result)
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
