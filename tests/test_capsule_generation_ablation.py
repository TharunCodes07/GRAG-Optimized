from dataclasses import replace
from types import SimpleNamespace
from src.adapters.storage.graph_store import GraphNode, GraphEdge
from src.optimized_grag.graph import LocalGraph
from scripts.capsule_generation_ablation import (Variant, build, bounded_communities,
    allowed_edges, execute, score, samples)


def fixture_graph():
    return LocalGraph.from_nodes_edges([GraphNode(id=n,labels=('Entity',),properties={'name':n}) for n in 'abcdef'],[
        GraphEdge(id='ab',source_id='a',target_id='b',type='R'),
        GraphEdge(id='bc',source_id='b',target_id='c',type='S'),
        GraphEdge(id='bd',source_id='b',target_id='d',type='S'),
        GraphEdge(id='de',source_id='d',target_id='e',type='T')])


def test_strict_capsule_scope_blocks_boundary_facts():
    graph=fixture_graph()
    answer,visits,scanned,truncated=execute(graph,'a',[('r','out'),('s','out')],{'ab','bc'})
    assert answer=={'c'} and 'd' not in answer
    assert visits==2 and scanned==3 and not truncated
    # Scoring annotations cannot change the graph execution result.
    assert score(answer,{'c'})['em']==1 and score(answer,{'d'})['em']==0


def test_abstention_and_fact_reuse_policy():
    graph=fixture_graph()
    assert execute(graph,'a',None,{'ab'})[0]==set()
    assert execute(graph,'a',[('R','out'),('R','in')],{'ab'})[0]==set()
    # Reaching a visit cap during an intermediate hop must not return that
    # hop's nodes as if the requested multi-hop plan had completed.
    answer,_,_,truncated=execute(graph,'a',[('R','out'),('S','out')],{'ab','bc','bd'},max_visits=1)
    assert truncated and answer==set()


def test_whole_capsule_budget_skips_oversize_without_edge_pruning():
    candidate=lambda edges:SimpleNamespace(capsule=SimpleNamespace(edge_ids=set(edges)))
    rows=[candidate('abcd'),candidate('xy'),candidate('yz')]
    assert allowed_edges(rows,'edge1000',3)==set('xyz')
    assert allowed_edges(rows,'top8')==set('abcdxyz')


def test_community_splitting_retains_disconnected_members_and_budget():
    graph=fixture_graph()
    regions=bounded_communities(graph,[set('abcde'),{'f'}],2)
    assert set().union(*(r.node_ids for r in regions))==set('abcdef')
    assert sum(len(r.node_ids) for r in regions)==6
    assert all(len(r.node_ids)<=2 for r in regions)
    for r in regions:
        if len(r.node_ids)==2:
            a,b=sorted(r.node_ids)
            assert b in {n for n,e in graph.neighbors(a)}


def test_small_real_builder_is_deterministic_and_coverage_repaired():
    graph=fixture_graph();variant=Variant('tiny',nodes=2,edges=1)
    first=build(graph,variant,42);second=build(graph,variant,42)
    assert [(c.node_ids,c.edge_ids) for c in first.capsules]==[(c.node_ids,c.edge_ids) for c in second.capsules]
    assert set().union(*(c.node_ids for c in first.capsules))==set(graph.nodes)
    assert all(len(c.node_ids)<=2 and len(c.edge_ids)<=1 for c in first.capsules)


def test_historical_ids_are_removed_before_deterministic_sampling(tmp_path,monkeypatch):
    qa=tmp_path/'qa_test.txt';types=tmp_path/'qa_test_qtype.txt'
    qa.write_text(''.join(f'who directed [film{i}]?\tperson{i}\n' for i in range(10)))
    types.write_text('movie_to_director\n'*10)
    monkeypatch.setattr('scripts.capsule_generation_ablation._find_metaqa_file',
        lambda root,*parts:types if parts[-1].endswith('qtype.txt') else qa)
    historical={f'metaqa:{hop}-hop:vanilla:test:{i}' for hop in (1,2,3) for i in (0,1)}
    first=samples(tmp_path,'test',4,123,historical)
    assert first==samples(tmp_path,'test',4,123,historical)
    assert len(first)==12 and not historical & {row['id'] for row in first}
