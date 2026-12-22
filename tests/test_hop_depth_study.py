"""Check depth semantics, delivered-only evidence, and upstream source parity."""
from __future__ import annotations

import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
os.environ['TIKTOKEN_CACHE_DIR'] = str(ROOT / 'artifacts/cache/microsoft_graphrag/tokenizer_cache')
from benchmark_hop_depth import evidence, expand, source_context, indexed_filter


def test_maximum_reach_with_cycles_and_branching():
    edges = [('A', 'B'), ('B', 'C'), ('C', 'D'), ('A', 'X'), ('X', 'B')]
    incident = {n: [] for n in 'ABCDX'}
    adjacent = {n: set() for n in incident}
    for i, (a, b) in enumerate(edges):
        r = SimpleNamespace(id=str(i))
        incident[a].append(r)
        incident[b].append(r)
        adjacent[a].add(b)
        adjacent[b].add(a)
    names = {n: SimpleNamespace(title=n) for n in incident}
    for depth, expected_facts, expected_selected in [(1, 2, {'A'}), (2, 4, {'A', 'B', 'X'}), (3, 5, {'A', 'B', 'X', 'C'})]:
        selected, stats = expand('A', depth, names, incident, adjacent)
        assert {x.title for x in selected} == expected_selected
        assert stats['candidate_facts'] == expected_facts
        assert sum(stats['entity_layers']) == len(expected_selected)


def test_only_explicit_in_context_facts_receive_credit():
    records = {
        'relationships': pd.DataFrame({'id': ['1', '9'], 'in_context': [True, False]}),
        'sources': pd.DataFrame({'id': ['2', '3'], 'in_context': [True, False]}),
        'entities': pd.DataFrame({'id': ['99', '100'], 'in_context': [True, False]}),
        'reports': pd.DataFrame({'id': ['4']}),
    }
    assert evidence(records, {'99': [5], '100': [6]}) == [1, 2, 5]


@pytest.mark.parametrize('budget', [20, 60, 300])
def test_indexed_sources_match_official_order_and_token_boundary(budget):
    from graphrag.data_model.entity import Entity
    from graphrag.data_model.relationship import Relationship
    from graphrag.data_model.text_unit import TextUnit
    from graphrag.query.structured_search.local_search.mixed_context import LocalSearchMixedContext
    from graphrag.tokenizer.get_tokenizer import get_tokenizer
    rels = [
        Relationship(id='r1', short_id='1', source='A', target='B', text_unit_ids=['u1', 'u2']),
        Relationship(id='r2', short_id='2', source='A', target='C', text_unit_ids=['u1']),
        Relationship(id='r3', short_id='3', source='B', target='C', text_unit_ids=['u3']),
    ]
    units = [
        TextUnit(id='u1', short_id='1', text='A connects to B and C.', relationship_ids=['r1', 'r2']),
        TextUnit(id='u2', short_id='2', text='A connects to B.', relationship_ids=None),
        TextUnit(id='u3', short_id='3', text='B connects to C.', relationship_ids=['r3']),
    ]
    selected = [Entity(id='A', short_id='1', title='A', text_unit_ids=['u2', 'missing', 'u1']), Entity(id='B', short_id='2', title='B', text_unit_ids=['u1', 'u2', 'u3'])]
    builder = LocalSearchMixedContext.__new__(LocalSearchMixedContext)
    builder.relationships = {r.id: r for r in rels}
    builder.text_units = {u.id: u for u in units}
    builder.tokenizer = get_tokenizer()
    incident = {n: [r for r in rels if n in (r.source, r.target)] for n in 'ABC'}
    expected = builder._build_text_unit_context(selected_entities=selected, max_context_tokens=budget)
    actual = source_context(builder, selected, incident, budget)
    assert actual[0] == expected[0]
    assert actual[1]['sources'].equals(expected[1]['sources'])


@pytest.mark.parametrize('cap', [1, 3, 10])
def test_indexed_relationships_preserve_upstream_ties_and_mutual_links(cap):
    from copy import deepcopy
    from graphrag.data_model.entity import Entity
    from graphrag.data_model.relationship import Relationship
    from graphrag.query.context_builder.local_context import _filter_relationships
    pairs = [('A', 'B'), ('A', 'C'), ('B', 'C'), ('X', 'A'), ('A', 'Y'), ('X', 'B'), ('C', 'Y'), ('Y', 'Z'), ('B', 'A')]
    rels = [Relationship(id=f'r{i}', short_id=str(i), source=a, target=b, rank=i % 3) for i, (a, b) in enumerate(pairs)]
    selected = [Entity(id=n, short_id=n, title=n) for n in ('A', 'B')]
    expected_rels = deepcopy(rels)
    expected = _filter_relationships(selected, expected_rels, cap, 'rank')
    incident = {n: [r for r in rels if n in (r.source, r.target)] for n in 'ABCXYZ'}
    actual = indexed_filter(selected, rels, cap, 'rank', incident=incident)
    assert [(r.id, r.attributes) for r in actual] == [(r.id, r.attributes) for r in expected]
