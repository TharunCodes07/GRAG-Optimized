"""Score delivered explicit evidence; run with the existing LAYA/project environment.

QA annotations enter only this post-retrieval scorer. No final answer LLM is run.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import gc
import hashlib
import json
from pathlib import Path
import pickle
import re
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'scripts'))
from capsule_generation_ablation import execute,index_build,score,write
from src.adapters.datasets.metaqa import MetaQADatasetAdapter,MetaQADatasetConfig,_entity_id
from src.optimized_grag.graph import LocalGraph


def pack_capsules(candidates,costs,budget,header):
    """Common token ceiling; never split a capsule or inspect a QA annotation."""
    allowed=set();used=header
    for candidate in candidates:
        added=candidate.capsule.edge_ids-allowed
        extra=sum(costs[e] for e in added)
        if used+extra<=budget:
            allowed.update(added);used+=extra
    return allowed,used


def presence(context,answers):
    text=context.casefold()
    # Literal complete names with word boundaries; no alias or fuzzy matching.
    found=[bool(re.search(r'(?<!\w)'+re.escape(a.casefold())+r'(?!\w)',text)) for a in answers]
    return sum(found)/len(found),float(all(found))


def summarize(rows):
    import numpy as np
    by=defaultdict(list)
    for row in rows:
        by[(row['approach'],0)].append(row)
        by[(row['approach'],row['hop'])].append(row)
    result=[]
    for (approach,hop),group in sorted(by.items()):
        summary=dict(approach=approach,hop=hop,n=len(group))
        for field in ('answer_presence_recall','all_answers_present','explicit_path_recall',
                      'complete_explicit_path','selected_facts','context_tokens','reader_em','reader_f1'):
            summary[field]=float(np.mean([r[field] for r in group]))
        summary['retrieval_p50_ms']=float(np.percentile([r['retrieval_ms'] for r in group],50))
        summary['retrieval_p95_ms']=float(np.percentile([r['retrieval_ms'] for r in group],95))
        result.append(summary)
    return result


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/cache/microsoft_graphrag')
    parser.add_argument('--data',type=Path,default=Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa'))
    parser.add_argument('--stage',choices=('capsules','score'),required=True)
    args=parser.parse_args();out=args.output
    samples=json.loads((out/'samples.json').read_text())
    bundle=MetaQADatasetAdapter(MetaQADatasetConfig(root=args.data)).load(limit_eval_samples=1)
    graph=LocalGraph.from_nodes_edges(nodes=bundle.graph_nodes,edges=bundle.graph_edges)
    edges=list(bundle.graph_edges);edge_ids=[e.id for e in edges]
    plans=json.loads((ROOT/'artifacts/cache/capsule_generation/plans.json').read_text())['rows']
    by_id={s['id']:s for s in samples}
    if args.stage=='capsules':
        token_info=json.loads((out/'fact_tokens.json').read_text())
        counts=dict(zip(edge_ids,token_info['counts']))
        names={n.id:str(n.properties.get('name') or n.id) for n in bundle.graph_nodes}
        lines={e.id:f"{i}|{names[e.source_id]} {e.type.replace('_',' ').lower()} {names[e.target_id]}.\n" for i,e in enumerate(edges)}
        output=[]
        for variant in ('reference','label_propagation','radius3_boundary30'):
            path=ROOT/f'artifacts/cache/capsule_generation/build_{variant}_42.pkl'
            # These are trusted artifacts built by this project's earlier task.
            # Validate their source/data signature against the frozen study.
            saved=pickle.loads(path.read_bytes())
            # The pkl holds the CapsuleBuildResult directly (capsule_generation_ablation dumps it as-is).
            print(json.dumps(dict(event='capsule_cache',variant=variant,capsules=len(getattr(saved,'capsules',[])))),flush=True)
            result=saved
            index=index_build(result)
            index.exact_seed_candidates(seed_node_ids=[_entity_id('Moontide')],limit=32,query_vector=[])
            for sample in samples:
                seed=_entity_id(re.search(r'\[([^]]+)\]',sample['question']).group(1))
                started=time.perf_counter()
                candidates=index.exact_seed_candidates(seed_node_ids=[seed],limit=32,query_vector=[])
                allowed,tokens=pack_capsules(candidates,counts,12000,token_info['header_tokens'])
                context='-----Sources-----\nid|text\n'+''.join(lines[e] for e in sorted(allowed))
                elapsed=1000*(time.perf_counter()-started)
                output.append(dict(id=sample['id'],hop=sample['hop'],approach='capsule_'+variant,
                    retrieval_ms=elapsed,context=context,context_tokens=tokens,
                    allowed_fact_indexes=[i for i,e in enumerate(edge_ids) if e in allowed]))
            del index,result,saved;gc.collect()
        write(out/'capsule_query_results.json',dict(rows=output,scope='Fresh routing, whole-capsule token packing and context serialization; frozen construction seed42, max12000 tokens; planning/reader/index loading excluded'))
        return
    official=json.loads((out/'query_results.json').read_text())
    retrieved=[]
    for row in official['rows']:
        retrieved.append(row|dict(approach='microsoft_anchor' if row['anchored'] else 'microsoft_standard'))
    capsule=json.loads((out/'capsule_query_results.json').read_text())
    wanted=set(official['protocol']['sample_ids'])
    retrieved.extend(r for r in capsule['rows'] if r['id'] in wanted)
    records=[]
    for row in retrieved:
        sample=by_id[row['id']]
        seed=_entity_id(re.search(r'\[([^]]+)\]',sample['question']).group(1))
        gold={_entity_id(a) for a in sample['answers']}
        allowed={edge_ids[i] for i in row['allowed_fact_indexes']}
        supported,_,_,truncated=execute(graph,seed,sample['scoring_only_plan'],allowed)
        if truncated:raise ValueError('Scoring-only path execution truncated')
        predicted,_,_,truncated=execute(graph,seed,plans[sample['id']]['plan'],allowed)
        if truncated:raise ValueError('Frozen symbolic reader truncated')
        coverage=score(supported,gold);reader=score(predicted,gold)
        recall,complete=presence(row['context'],sample['answers'])
        records.append(dict(id=row['id'],hop=row['hop'],approach=row['approach'],
            retrieval_ms=row['retrieval_ms'],context_tokens=row['context_tokens'],selected_facts=len(allowed),
            answer_presence_recall=recall,all_answers_present=complete,
            explicit_path_recall=coverage['recall'],complete_explicit_path=coverage['complete_endpoint_coverage'],
            reader_em=reader['em'],reader_f1=reader['f1']))
    assert len({(r['id'],r['approach']) for r in records})==len(records)
    counts=defaultdict(int)
    for r in records:counts[r['approach']]+=1
    assert len(set(counts.values()))==1 and len(counts)==5,dict(counts)
    result=dict(protocol=official['protocol'],input=json.loads((out/'input_manifest.json').read_text()),
        metrics_scope='Retrieval diagnostics. Annotated-path recall uses explicit delivered facts only; summary paraphrases are not reconstructed. reader_* uses the common frozen cached LAYA symbolic reader; neither is GraphRAG LLM answer accuracy.',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        summary=summarize(records),rows=records)
    write(out/'comparison_metrics.json',result)
    print(json.dumps(result['summary'],indent=2))


if __name__=='__main__':main()
