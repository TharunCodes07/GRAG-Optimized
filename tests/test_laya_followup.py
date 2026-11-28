"""Follow-up contracts; no model download or GPU required."""
import importlib.util
from pathlib import Path
import random
import sys

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0,str(SCRIPTS))
import laya_followup as followup


def test_mask_preserves_question_and_removes_identity():
    assert followup.masked('Who wrote [A Film]?') == 'Who wrote [entity]?'
    assert followup.seed_of('Who wrote [A Film]?') == 'A Film'


def test_equivalent_paths_and_omission_need_all_correct_options_removed(tmp_path):
    kbfile=tmp_path/'kb.txt'
    kbfile.write_text('Film|written_by|Person\nFilm|directed_by|Person\n',encoding='utf8')
    kb=followup.NativeKB(kbfile,allow_repeated_relations=True)
    candidates,_=kb.candidates('Writers and directors of [Film]','Film',limit=13)
    # Scoring can accept multiple equivalent endpoint sets; labels are dynamic.
    valid=[p for p in candidates if kb.execute('Film',p)[0]==['Person']]
    assert len(valid)>=2
    request,mapping=followup.make_request('Who created [entity]?',candidates,random.Random(1))
    labels=[k for k,p in mapping.items() if p in valid]
    for label in labels:
        del mapping[label]
        del request['questions']['path']['criteria'][label]
    assert all(p not in valid for p in mapping.values())
    assert sum(p is None for p in mapping.values())==1
    assert list(mapping)==list(request['questions']['path']['criteria'])


def test_followup_keeps_inverse_repeat_and_source_constraint(tmp_path):
    path=tmp_path/'kb.txt'
    path.write_text('Film|starred_actors|A\nFilm|starred_actors|B\n',encoding='utf8')
    kb=followup.NativeKB(path,allow_repeated_relations=True)
    plan=(('starred_actors','in'),('starred_actors','out'))
    assert plan in kb.candidates('Coactors of [A]','A',limit=13)[0]
    assert kb.execute('A',plan)[0]==['B']
    assert kb.execute('A',plan,allowed_lines={0})[0]==[]


def test_fact_reuse_is_forbidden_but_distinct_fact_entity_loop_is_valid(tmp_path):
    path=tmp_path/'kb.txt'
    path.write_text('Film|directed_by|Person\nFilm|written_by|Person\nOther|directed_by|Person\nOther|release_year|2000\nFilm|release_year|1990\n',encoding='utf8')
    kb=followup.NativeKB(path,allow_repeated_relations=True)
    # The source film must not leak back through the same inverse fact.
    assert kb.execute('Film',(('directed_by','out'),('directed_by','in'),('release_year','out')))[0]==['2000']
    # Revisiting the same entity via two different facts is meaningful.
    assert kb.execute('Person',(('directed_by','in'),('written_by','out')))[0]==['Person']


def test_adapter_initialization_and_merge_preserve_function():
    import torch
    model=torch.nn.Module()
    model.encoder=torch.nn.Sequential(torch.nn.Linear(7,11),torch.nn.GELU(),torch.nn.Linear(11,5))
    x=torch.randn(3,7)
    expected=model.encoder(x).detach()
    followup.attach_adapters(model,rank=2)
    torch.testing.assert_close(model.encoder(x),expected)
    with torch.no_grad():
        model.encoder[0].lora_B.normal_(std=.1)
        model.encoder[2].lora_B.normal_(std=.1)
    expected=model.encoder(x).detach()
    followup.merge_adapters(model)
    torch.testing.assert_close(model.encoder(x),expected,rtol=1e-5,atol=1e-6)
    assert not any('lora_' in n for n,p in model.named_parameters())
