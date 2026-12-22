"""Round-two construction, routing, audit, decision and identity boundaries."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as NS
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from src.optimized_grag.retrieval.capsule_paths import build_metadata, retrieve, LIMITS, audit_delivery
from src.optimized_grag.retrieval.capsule_paths_round2 import (diverse_postings,postings_hash,
    build_boundary_extensions,metadata_view,retrieve_round2,base_inventory,canonical_hash)
from verify_capsule_paths_round2 import (verify_extensions,normalize,select_cohort,inventory_history,
    identity_lines,fixed_selection,verify_matrix,bootstrap)
from score_microsoft_comparison import pack_capsules
from benchmark_capsule_paths_round2 import valid_lock,object_sha

def edge(i,s,t,r='R'):return NS(id=i,source_id=s,target_id=t,type=r)
def cap(i,es,nodes=(),boundary=()):
    return NS(id=i,edges=es,edge_ids={e.id for e in es},node_ids=set(nodes)|{n for e in es for n in (e.source_id,e.target_id)},boundary_node_ids=set(boundary))
class Index:
    def __init__(self,caps):self.caps=caps
    def exact_seed_candidates(self,**kw):return [NS(capsule=c) for c in self.caps]
    def neighbors(self,*a,**kw):raise AssertionError('global adjacency')
def construction(caps,edges):
    graph={e.id:e for e in edges};costs={e.id:1 for e in edges}
    views,manifest=build_boundary_extensions(caps,graph,costs,expected_missing=None)
    assert verify_extensions(caps,graph,costs,manifest)['passed']
    return views,manifest,costs

def test_diversifies_all_hosts_and_completes_complementary_path():
    a=edge('a','S','A');bs=[edge(f'b{i}','A',f'Z{i}') for i in range(3)]
    complement=edge('c','A','NEW')
    caps=[cap('seed',[a])]+[cap(f'c{i}',bs) for i in range(4)]+[cap('z',[complement])]
    costs={e.id:1 for c in caps for e in c.edges};base=build_metadata(caps,costs)
    diverse=metadata_view(base,postings=diverse_postings(base))
    assert base.postings['A','R','out']==('c0','c1','c2','c3')
    assert diverse.postings['A','R','out']==('c0','z')
    b=retrieve(Index(caps[:1]),'S',[('R','out')]*2,base,costs,7,100,'B',pack_capsules)
    d=retrieve(Index(caps[:1]),'S',[('R','out')]*2,diverse,costs,7,100,'B',pack_capsules)
    assert b.allowed=={'a','b0','b1','b2'} and d.allowed==b.allowed|{'c'}
    assert d.counters['posting_requests_step2']==4 and d.counters['extra_capsules']==2
    assert len(d.admitted)==len(set(d.admitted))
    saturated=retrieve(Index(caps[:1]),'S',[('R','out')]*2,diverse,costs,7,100,'B',pack_capsules,limits=replace(LIMITS,extra=1))
    assert saturated.counters['extra_saturated'] and 'c' not in saturated.allowed
    assert diverse_postings(build_metadata(list(reversed(caps)),costs))==diverse.postings
    assert diverse_postings(base)['Z0','R','in']==('c0',)

def test_hash_seed_posting_determinism():
    code="from types import SimpleNamespace as N; from src.optimized_grag.retrieval.capsule_paths_round2 import diverse_postings,postings_hash; m=N(buckets={c:{('R','out'):{'A':tuple((e,e) for e in es)}} for c,es in [('a',{'1','2'}),('b',{'2'}),('c',{'3'})]}); print(postings_hash(diverse_postings(m)))"
    import os
    outputs=[subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT,env=dict(os.environ,PYTHONHASHSEED=str(seed))) for seed in (0,123)]
    assert outputs[0]==outputs[1]

def test_extensions_from_both_endpoints_base_immutable_and_no_chaining():
    a=edge('a','A','X');b=edge('b','B','Y');missing=edge('m','A','B');chain=edge('n','B','Z')
    caps=[cap('a',[a]),cap('b',[b])];before=base_inventory(caps)
    views,m,costs=construction(caps,[a,b,missing,chain])
    assert set(m['hosts']['a']['edges'])=={'m'}
    assert set(m['hosts']['b']['edges'])=={'m','n'}
    assert before==base_inventory(caps) and all('m' not in c.edge_ids for c in caps)
    assert all(isinstance(c.edge_ids,frozenset) and isinstance(c.edges,tuple) for c in views)
    assert m['coverage']['missing_after']==0 and m['added_memberships']==3

def test_no_room_and_exact_boundary_cap():
    a=edge('a','A','X');missing=edge('m','A','NEW')
    caps=[cap('c',[a],nodes={f'n{i}' for i in range(898)})]
    views,m,_=construction(caps,[a,missing]);assert m['unplaced'] and not m['hosts']
    caps=[cap('c',[a],nodes={f'n{i}' for i in range(269)},boundary={f'n{i}' for i in range(270)})]
    views,m,_=construction(caps,[a,missing]);assert len(views[0].boundary_node_ids)==271

def test_64_edge_and_node_limit_no_group_splitting():
    base=edge('a','A','X');many=[edge(f'm{i}','A',f'N{i}') for i in range(65)]
    views,m,_=construction([cap('c',[base])],[base,*many])
    assert not m['hosts'] and len(m['unplaced'])==66
    views,m,_=construction([cap('c',[base])],[base,*many[:64]])
    assert len(m['hosts']['c']['edges'])==len(m['hosts']['c']['nodes'])==64

def test_conflicting_signature_rejected():
    with pytest.raises(ValueError,match='signature'):
        build_boundary_extensions([cap('c',[edge('a','A','X')])],{'a':edge('a','A','Y')},{'a':1},expected_missing=None)

@pytest.mark.parametrize('plan',[None,[('R','out')],[('Q','out'),('R','out')]])
def test_H_fallback_is_base_and_saved_membership_accounting(plan):
    a=edge('a','S','A');b=edge('b','A','B');m=edge('m','A','NEW')
    caps=[cap('c',[a,b])];views,manifest,costs=construction(caps,[a,b,m])
    base=build_metadata(caps,costs);hm=build_metadata(views,costs)
    hm=replace(hm,seed_memberships=base.seed_memberships)
    result,active=retrieve_round2(Index(caps),'S',plan,base,hm,costs,7,100,'H',pack_capsules)
    assert result.allowed=={'a','b'} and result.counters['fallback']
    record=json.loads(json.dumps(dict(admitted=result.admitted,opened=result.counters['opened_memberships'])))
    assert record['opened']==sum(len(active.capsules[c].edge_ids) for c in record['admitted'])
    assert result.counters['seed_memberships']==base.seed_memberships['S']
    assert record['opened']==(3 if plan and len(plan)>1 else 2)
    assert all(e in base.capsules[c].edge_ids for e,c in result.sources.items())

def test_D_cannot_see_added_or_unadmitted_edges():
    a=edge('a','S','A');m=edge('m','A','B');caps=[cap('c',[a])]
    views,manifest,costs=construction(caps,[a,m]);base=build_metadata(caps,costs)
    d=metadata_view(base,postings=diverse_postings(base));h=build_metadata(views,costs)
    for mode,meta,expected in [('D',d,{'a'}),('H',h,{'a','m'})]:
        result,_=retrieve_round2(Index(caps),'S',[('R','out')]*2,base,meta,costs,7,100,mode,pack_capsules)
        assert result.allowed==expected
    result,_=retrieve_round2(Index([]),'S',[('R','out')]*2,base,h,costs,7,100,'H',pack_capsules)
    assert result.allowed==set()
    with pytest.raises(ValueError):retrieve_round2(Index(caps),'S',None,base,h,costs,7,100,'Z',pack_capsules)

def test_manifest_mutation_and_version_rejected():
    a=edge('a','A','X');m=edge('m','A','Y');caps=[cap('c',[a])]
    views,manifest,costs=construction(caps,[a,m]);manifest['hosts']['c']['nodes']=[]
    with pytest.raises(AssertionError):verify_extensions(caps,{'a':a,'m':m},costs,manifest)

def test_identity_normalization_physical_lines_dedup_and_train_collision(tmp_path):
    path=tmp_path/'qa_test.txt';path.write_text('Who [A]?\tx\n\nWho [B]?\ty\nWHO [A]?\tz\n',encoding='utf8')
    rows=list(identity_lines(path,3,'test'));assert [r['physical_line'] for r in rows]==[0,2,3]
    assert normalize(' ＷＨＯ   [A]? ')==normalize('who [A]?')
    selected,n=select_cohort(rows,set(),{normalize('Who [B]?')},n=1)
    assert n==1 and selected[0]['physical_line']==0
    assert select_cohort(rows,set(),set(),n=3)==([],2)
    assert select_cohort(list(reversed(rows)),set(),set(),n=2)==select_cohort(rows,set(),set(),n=2)

def test_history_identity_formats_credentials_and_empty_stub(tmp_path):
    root=tmp_path/'artifacts';root.mkdir();out=tmp_path/'new';out.mkdir()
    (root/'stub.json').write_text('{}')
    for name,text in [('bare.csv','id,query\nx,Who [A]?\n'),('a.md','| x | Who [B]? |\n'),('b.log','state=Who [C]?\n'),('id.tsv','metaqa:3:test:7\tx\n')]:
        (root/name).write_text(text)
    (root/'groq_api_key.txt').write_text('must never open')
    official=[dict(id=f'metaqa:3-hop:vanilla:test:{i}',question=f'Who [{e}]?') for i,e in enumerate('ABC')]
    result=inventory_history([tmp_path],out,official)
    assert set(result['ids'])=={r['id'] for r in official}|{'metaqa:3-hop:vanilla:test:7'}
    assert not any('api_key' in x['path'] for x in result['sources'])
    assert any('api_key' in x['path'] for x in result['skipped'])
    assert result['label']=='disjoint from documented history only'

def summary_fixture(d=.81,h=.82):
    rows=[]
    for mode,f1 in [('B',.8),('D',d),('H',h)]:
        for hop in (0,1,2,3):
            rows.append(dict(approach=mode,hop=hop,f1=f1 if hop==3 else .9,em=.8,
                total_ms_p50=10,total_ms_p95=20,**{k+'_count':0 for k in ('hard_trip','overflow','budget_violations','provenance_violations')}))
    return rows
@pytest.mark.parametrize('d,h,winner',[(.81,.82,'H'),(.81,.819,'D'),(.809,.81,'H'),(.809,.809,'B')])
def test_exact_threshold_and_ties(d,h,winner):
    assert fixed_selection(summary_fixture(d,h),{'D':True,'H':True})['winner']==winner

def test_missing_duplicate_dev_rows_rejected():
    with pytest.raises(ValueError):verify_matrix([],[],{})

def test_stale_lock_fails_before_any_test_access(tmp_path,monkeypatch):
    path=tmp_path/'selection_lock.json';path.write_text(json.dumps(dict(lock_sha256='bad')))
    monkeypatch.setattr(Path,'read_bytes',lambda p: (_ for _ in ()).throw(AssertionError('forbidden test access')))
    with pytest.raises(AssertionError):valid_lock(NS(lock=path,output=tmp_path,data=tmp_path))

def test_stratified_bootstrap_null_failures_retained():
    rows=[dict(id=str(i),approach=m,hop=h,f1=v,em=v,recall=v) for i,(h,v) in enumerate([(1,0),(1,1),(2,1),(3,0)]) for m in ('B','D')]
    result=bootstrap(rows,'D',stratified=True)
    assert result['n']==4 and result['f1']==.5 and result['f1_delta_ci95']==[0,0]
