"""Verify fresh evaluation identities and gold availability; never alter retrieval."""
import argparse, gc, json, sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_framework import load_inputs
from src.evaluation.core import normalize_text, gold_evidence_items

def read_questions(folder):
    path=folder/'retrieval_records.jsonl'
    if not path.exists(): return set()
    return {normalize_text(json.loads(line)['question']) for line in path.read_text(encoding='utf8').splitlines()}

def main():
    args=argparse.Namespace(phase='final',questions=100,dev_questions=12,wiki_rows=200,wiki_dev_rows=100,output='reports/framework_v8')
    report={}
    for dataset in ['metaqa','multihop_rag','2wiki']:
        bundle,groups,_,_=load_inputs(dataset,args)
        corpus=' '.join(normalize_text(d.text) for d in bundle.documents)
        for group,samples in groups.items():
            questions=[normalize_text(s.question) for s in samples]
            dev=read_questions(ROOT/args.output/'dev'/group)
            old=read_questions(ROOT/'reports/matched_v7/retrieval'/group)
            gold=[item for s in samples for item in gold_evidence_items(s)]
            text_covered=sum(any(normalize_text(t) in corpus for t in item.texts if normalize_text(t)) for item in gold)
            report[group]={'questions':len(samples),'unique_normalized_questions':len(set(questions)),
                'duplicate_questions':[q for q,n in Counter(questions).items() if n>1],
                'overlap_development_questions':sorted(set(questions)&dev),
                'overlap_previous_v7_questions':sorted(set(questions)&old),
                'gold_text_items':len(gold),'gold_text_items_present_in_corpus':text_covered,
                'gold_text_coverage_proxy':text_covered/len(gold) if gold else None,
                'corpus_documents':len(bundle.documents),'sample_ids':[s.id for s in samples]}
            print(group,{k:v for k,v in report[group].items() if k not in {'sample_ids','duplicate_questions','overlap_development_questions','overlap_previous_v7_questions'}},flush=True)
        del bundle,groups,corpus;gc.collect()
    target=ROOT/args.output/'sampling_audit.json'
    target.write_text(json.dumps(report,indent=2),encoding='utf8')
    if any(r['duplicate_questions'] or r['overlap_development_questions'] or r['overlap_previous_v7_questions'] for r in report.values()):
        raise SystemExit('Sample identity audit failed; see sampling_audit.json')
    print('Sample identity audit passed.',flush=True)
if __name__=='__main__':main()