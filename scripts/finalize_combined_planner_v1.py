"""Seal the already-written TRAIN/validation V1; no generation or model calls.

Retain completed records, recheck supplied-option support, and write a compact
manifest. Optional held-out experiments in the cache are not part of this V1.
"""
from collections import Counter
import json
from pathlib import Path

from build_combined_planner_dataset import (OUT, ROOT, KB, coverage, norm, digest,
    dumps, filehash, write_json, setup_tokenizer, PRIOR, packing_audit)


def main():
    previous = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    index = {}
    with (OUT/'provenance.jsonl').open(encoding='utf8') as f:
        for line in f:
            i=json.loads(line)
            if i['split'] in {'train','validation'} and i['policy']=='oracle_complete':
                index[i['input_sha256']]=i
    seen, question_groups, facts, counts, categories, tokens = set(), {}, {}, {}, {}, {}
    provenance, corrected, kbs, samples = [], 0, {}, {}
    for split in ('train','validation'):
        counts[split], categories[split], tokens[split] = Counter(), Counter(), Counter()
        target = OUT/('v1_'+split+'.jsonl')
        with (OUT/(split+'.jsonl')).open(encoding='utf8') as src, target.open('w',encoding='utf8',newline='\n') as dst:
            for line in src:
                r=json.loads(line)
                h=digest(dict(state=r['state'],questions=r['questions']))
                assert h not in seen
                seen.add(h)
                i=index[h]
                assert i['split']==split and i['official_split'] in {'train','repository_hash_train'}
                qkey=norm(i['question'])
                assert qkey not in question_groups or question_groups[qkey]==split
                question_groups[qkey]=split
                family=(i['source'],i['family'])
                assert family not in facts or facts[family]==split
                facts[family]=split
                units={u['key']:u for u in i['passages'].values()}
                valid=[]
                for label, keys in i['option_map'].items():
                    if keys is None:
                        continue
                    assert all(k in units for k in keys)
                    if i['source']=='metaqa':
                        path=i['required_support'][0]['origin']['path']
                        if path not in kbs:
                            kbs[path]=KB(Path(path))
                        allowed={units[k]['origin']['kb_line_zero_based'] for k in keys}
                        answer=kbs[path].execute(i['seed'],i['plan'],allowed=allowed)
                        sufficient={norm(x) for x in answer}=={norm(x) for x in i['answers']}
                    else:
                        sufficient=coverage([units[k] for k in keys],i['required_support'])=={u['key'] for u in i['required_support']}
                    if sufficient:
                        valid.append(label)
                if not valid:
                    valid=[k for k,v in i['option_map'].items() if v is None]
                assert valid
                criteria=r['questions']['evidence']['criteria']
                gold={k:float(k in valid)/len(valid) for k in criteria}
                corrected += gold!=r['gold']['evidence']['probabilities']
                r['gold']['evidence']['probabilities']=gold
                i['valid_labels']=valid
                i['none_target']=all(i['option_map'][k] is None for k in valid)
                assert set(gold)==set(criteria)==set(i['option_map'])
                assert abs(sum(gold.values())-1)<1e-7
                assert i['packing']['sdk_compatible'] and i['packing']['shuffled_target_checked']
                dst.write(dumps(r)+'\n')
                provenance.append(i)
                counts[split][i['source']]+=1
                categories[split][i['source']+':'+i['category']]+=1
                tokens[split][i['packing']['bucket']]+=1
                samples.setdefault((split,i['source']),r)
    # One SDK check per source/split after the final probability mapping; all
    # states/options already passed actual SDK packing during construction.
    tok=setup_tokenizer(PRIOR,OUT)
    for r in samples.values():
        packing_audit(tok,r)
    with (OUT/'v1_provenance.jsonl').open('w',encoding='utf8',newline='\n') as f:
        for i in provenance:
            f.write(dumps(i)+'\n')
    files={p.name:dict(bytes=p.stat().st_size,sha256=filehash(p)) for p in
        [OUT/'v1_train.jsonl',OUT/'v1_validation.jsonl',OUT/'v1_provenance.jsonl']}
    manifest=dict(version='practical-v1', interface='state/questions.evidence choice/gold probabilities',
        counts=counts, categories=categories, unique_questions=len(question_groups),
        decision_records=len(provenance), token_buckets=tokens, files=files,
        sdk_revision=previous['sdk_revision'],base_revision=previous['base_revision'],
        seed=previous['seed'], source_hashes_file=str(OUT/'source_hashes.json'),
        prior_ids_excluded=previous['prior_ids_excluded'], historical_ids_excluded=previous['historical_ids_excluded'],
        source_weights=previous['source_weights'], corrected_joint_support_labels=corrected,
        checks=dict(jsonl_parse=True,grounded_supplied_option_labels=True,normalized_question_split_overlap=0,
            fact_family_split_overlap=0,exact_input_duplicates=0,label_id_mismatches=0,
            sdk_packing_checked_during_construction=True,final_sdk_source_split_samples=len(samples),
            model_training_or_inference=False),
        limits=['Annotation-defined document support; unannotated alternative proofs are not exhaustive.',
            'Oracle support intentionally supplied in this training curriculum; not retrieval performance.',
            'Longer records need the per-record max_len/head_max_len from provenance; no silent truncation.',
            'Null questions have no supervised evidence labels and are outside these training files.',
            'Optional cached heldout files are not part of practical V1; no generalization result is claimed.'])
    write_json(OUT/'v1_manifest.json',manifest)
    write_json(ROOT/'docs/combined_planner_v1_manifest.json',manifest)
    readme=f'''# Combined planner dataset: practical V1

Ready files: `v1_train.jsonl`, `v1_validation.jsonl`, `v1_provenance.jsonl`, `v1_manifest.json` in `{OUT}`.

{len(provenance):,} decisions from {len(question_groups):,} normalized natural source questions. Counts by split/source: `{dumps(counts)}`.

Each record gives a natural TRAIN question, full quoted evidence/KB facts and shuffled choices of passage bundles. Select a complete-support bundle or none if none of the supplied bundles suffices. Multiple valid alternatives share the gold probability. Model inputs contain no gold answers/type/hop/support labels; provenance is separate.

MetaQA uses official TRAIN vanilla/NTM questions for all three hops and source-line-identified facts, with no fact reuse in a witness. 2Wiki uses official TRAIN supporting sentence indices. MultiHop uses the repository deterministic TRAIN question partition and corpus-verified fact quotes with URL/date/span identity. Official held-out question/ID overlaps and prior recorded IDs are excluded. Document co-occurrence edges are never turned into factual predicates.

Train/validation questions and complete fact families are disjoint. Exact input duplicates and label mismatches: zero. All retained states/options passed pinned Laya SDK packing and target permutation checks during construction; six final source/split samples also passed after sealing. Seven focused construction tests pass. There was no training or inference. No full rebuild/retrieval benchmark was run.

Source question categories include MetaQA 1/2/3-hop compositions, 2Wiki compositional/inference/comparison/bridge-comparison, and MultiHop inference/comparison/temporal. Null cases remain in a separate unlabelled cache audit, outside V1 supervision. This teaches evidence selection, not an operation executor or universal reasoning. Labels follow supplied TRAIN annotations, not exhaustive alternative proof adjudication. Oracle-complete candidates are a curriculum, not realistic retrieval recall. Background KB facts/articles may be shared between splits. Generalization requires future testing.

Use source-balanced weights from the manifest rather than duplicating records. Packing budgets are in provenance (`head_max_len=256`, variable `max_len`); many full-evidence records exceed 512 tokens. `source_hashes.json` holds exact input paths/hashes. Files stay ignored locally; nothing is uploaded. MetaQA metadata: CC BY 3.0; 2Wiki repository: Apache 2.0 with Wikipedia text conditions separate; MultiHop README: ODC-BY, with news source text rights separate. No redistribution claim.

Recreate from raw local TRAIN sources using `scripts/build_combined_planner_dataset.py`, then seal with `scripts/finalize_combined_planner_v1.py`. The finalizer can be rerun cheaply on the completed cache. Optional older heldout artifacts are not part of this V1. Production defaults/checkpoints are untouched.
'''
    (OUT/'V1_README.md').write_text(readme,encoding='utf8')
    (ROOT/'docs/combined_planner_dataset.md').write_text(readme,encoding='utf8')
    print(dumps(manifest),flush=True)


if __name__=='__main__':
    main()
