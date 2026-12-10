"""Export MetaQA's authoritative KB for Microsoft's supported BYOG workflow.

No question, answer or supporting-path annotation is used in these tables.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--data',type=Path,default=Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa'))
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/cache/microsoft_graphrag')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    from src.adapters.datasets.metaqa import MetaQADatasetAdapter,MetaQADatasetConfig
    import pandas as pd
    bundle=MetaQADatasetAdapter(MetaQADatasetConfig(root=args.data)).load(limit_eval_samples=1)
    nodes={n.id:n for n in bundle.graph_nodes}
    names={k:str(v.properties.get('name') or k) for k,v in nodes.items()}
    facts={n:[] for n in nodes};links={n:[] for n in nodes};degree=dict.fromkeys(nodes,0)
    relationships=[];units=[]
    for i,edge in enumerate(bundle.graph_edges):
        source=names[edge.source_id];target=names[edge.target_id]
        text=f"{source} {edge.type.replace('_',' ').lower()} {target}."
        text_id=f'fact:{i}'
        relationships.append(dict(id=edge.id,human_readable_id=i,source=source,target=target,
            description=text,weight=1.,text_unit_ids=[text_id],rank=0))
        units.append(dict(id=text_id,human_readable_id=i,text=text,
            entity_ids=[edge.source_id,edge.target_id],relationship_ids=[edge.id],document_id=text_id))
        for node in {edge.source_id,edge.target_id}:
            links[node].append(text_id);degree[node]+=1
            if len(facts[node])<4:facts[node].append(text)
    entities=[dict(id=n,human_readable_id=i,title=names[n],type='NativeKBEntity',
        description=(names[n]+'. '+' '.join(facts[n]))[:800],text_unit_ids=links[n],degree=degree[n])
        for i,n in enumerate(sorted(nodes))]
    for row,edge in zip(relationships,bundle.graph_edges):row['rank']=degree[edge.source_id]+degree[edge.target_id]
    for name,rows in [('entities',entities),('relationships',relationships),('text_units',units)]:
        pd.DataFrame(rows).to_parquet(args.output/f'{name}.parquet',index=False)
    kb=next(args.data.rglob('kb.txt'))
    manifest=dict(kb_sha256=hashlib.sha256(kb.read_bytes()).hexdigest(),entities=len(entities),relationships=len(relationships),text_units=len(units),
        source='The same full native MetaQA graph and ID normalization used by the capsule experiments',
        descriptions='Names and first four incident KB facts, maximum800 characters, fixed without any QA annotations',
        scope='Microsoft supported Bring Your Own Graph inputs; extraction cost excluded from query latency')
    (args.output/'input_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(json.dumps(manifest),flush=True)


if __name__=='__main__':main()
