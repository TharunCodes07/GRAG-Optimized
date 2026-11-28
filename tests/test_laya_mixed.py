"""Focused integration tests for the opt-in mixed bundle experiment."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from laya_mixed_qa import request_for, fits, document_candidates, native_candidates
from build_combined_planner_dataset import KB


@pytest.fixture(scope='module')
def tok():
    from transformers import AutoTokenizer
    path=Path(__file__).resolve().parents[1]/'artifacts/cache/laya_mixed/base/tokenizer'
    if not path.exists():pytest.skip('opt-in pinned tokenizer not staged')
    return AutoTokenizer.from_pretrained(path,local_files_only=True)


def test_soft_distribution_and_shuffle(tok):
    from laya.train import items_from_rows,encode_item
    units=[dict(title='Fact',text=f'A | relation | {x}') for x in ('B','C','D')]
    r,mapping=request_for('Which entities relate to A?',units,[[0,1],[0,2],[1]])
    positives={k for k,v in mapping.items() if v in (0,1)}
    r['gold']={'evidence':{'probabilities':{k:float(k in positives)/2 for k in mapping}}}
    items,skipped=items_from_rows(tok,[r],2048,256);assert not skipped
    e=encode_item(tok,items[0],2048,256);perm=list(reversed(range(len(mapping))))
    shuffled=encode_item(tok,items[0],2048,256,perm)
    assert shuffled['target']==[e['target'][i] for i in perm]
    assert sorted(e['target'])==[0,0,.5,.5]
    assert 'gold' not in tok.decode(e['ids']).lower()


def test_runtime_complete_text_and_no_truncation(tok):
    sentence='Alpha announced the complete product specifications in the supplied report.'
    snippets=[SimpleNamespace(id=f's{i}',text=sentence+f' Company {i} published related specifications.',score=1.,
        document_id=f'd{i}',metadata={'title':f'Alpha company {i}'}) for i in range(4)]
    units,bundles,work=document_candidates('What did Alpha announce?',snippets,tok)
    assert bundles and fits(tok,'What did Alpha announce?',units,bundles)
    assert any(u['text']==sentence for u in units)
    r,_=request_for('What did Alpha announce?',units,bundles)
    assert sentence in r['state']


def test_native_capsule_membership(tok,tmp_path):
    path=tmp_path/'kb.txt';path.write_text('A|r|B\nB|s|C\nA|r|D\n',encoding='utf8')
    kb=KB(path)
    class Planner:
        def candidates(self,question,seed,limit):
            assert question=='What follows [A]?' and seed=='A'
            return [(('r','out'),),(('r','out'),('s','out'))],{}
    units,bundles,work=native_candidates('What follows [A]?',kb,Planner(),tok,{0,1})
    assert bundles
    assert {u['origin']['kb_line_zero_based'] for u in units}<={0,1}
    assert all('D' not in u['text'] for u in units)
