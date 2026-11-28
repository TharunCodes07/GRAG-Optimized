"""Cheap validation-only, content-blind checks prompted by perfect choice accuracy."""
from collections import Counter,defaultdict
import json
import re
from laya_mixed_train import DATA,OUT
from build_combined_planner_dataset import digest


def main():
    index={}
    with (DATA/'v1_provenance.jsonl').open(encoding='utf8') as f:
        for line in f:
            p=json.loads(line)
            if p['split']=='validation':index[p['input_sha256']]=p['source']
    result=defaultdict(lambda:defaultdict(list))
    with (DATA/'v1_validation.jsonl').open(encoding='utf8') as f:
        for line in f:
            r=json.loads(line);source=index[digest(dict(state=r['state'],questions=r['questions']))]
            criteria=r['questions']['evidence']['criteria'];target=r['gold']['evidence']['probabilities']
            refs={k:re.findall(r'P\d+',v) for k,v in criteria.items()}
            counts=Counter(p for values in refs.values() for p in values)
            rules=dict(largest={k:len(v) for k,v in refs.items()},
                shared_reference_frequency={k:sum(counts[p] for p in v) if v else -1 for k,v in refs.items()})
            for name,scores in rules.items():
                tied=[k for k,v in scores.items() if v==max(scores.values())]
                result[source][name].append(dict(correct=target[tied[0]]>0,
                    random_tie_expected_accuracy=sum(target[k]>0 for k in tied)/len(tied)))
    summary={s:{name:dict(n=len(v),canonical_tie_accuracy=sum(x['correct'] for x in v)/len(v),
        random_tie_expected_accuracy=sum(x['random_tie_expected_accuracy'] for x in v)/len(v)) for name,v in groups.items()} for s,groups in result.items()}
    payload=dict(scope='All V1 validation; targets used only to score fixed heuristics. Neither rule reads question or evidence content.',sources=summary)
    (OUT/'shortcut_audit.json').write_text(json.dumps(payload,indent=2)+'\n',encoding='utf8')
    print(json.dumps(payload))


if __name__=='__main__':main()
