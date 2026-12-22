"""Matched MetaQA hop-depth study; no QA labels enter retrieval.

Microsoft has no native max_hops knob. `ms_bfs_h*` is an explicit extension:
exact query entity -> undirected breadth expansion -> official local context
builders. Its indexed source assembly preserves official ordering and packing.
Stock LocalSearchMixedContext is reported separately. No answer LLM is used.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import importlib.metadata
import inspect
import json
import logging
import os
from pathlib import Path
import pickle
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
BASE = ROOT / 'artifacts/cache/microsoft_graphrag'
OUT = ROOT / 'artifacts/cache/hop_depth_indexed'
DATA = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding='utf8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(args):
    from capsule_pool_width_experiment import split_rows
    rows = split_rows(DATA, args.split)
    rows = [r for h in (1, 2, 3) for r in rows if r['hop'] == h][:] if not args.per_hop else [
        r for h in (1, 2, 3) for r in [x for x in rows if x['hop'] == h][:args.per_hop]]
    plans = json.loads((ROOT / f'artifacts/cache/capsule_pool_width/preds_{args.split}_cap24.json').read_text())['rows']
    assert all(r['id'] in plans for r in rows)
    dump(args.output / 'samples.json', rows)
    dump(args.output / 'protocol.json', dict(
        split=args.split, n=len(rows), ids=[r['id'] for r in rows], budget=args.budget, search_modes=args.modes.split(','),
        sample_sha256=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
        kb_sha256=digest(next(DATA.rglob('kb.txt'))),
        graph=json.loads((BASE / 'input_manifest.json').read_text()),
        planner='Frozen LAYA cap24; same per-query plan for all systems; inference excluded from every timed row',
        answer='Shared lexbeam reader on explicit delivered facts; strict plan execution also reported; no answer LLM',
        timing='Warm single-process retrieval and reader separately and summed; index/model loading excluded; stock includes fresh query embedding',
        audit_timing='Candidate-pool union diagnostics are computed after retrieval timing for every method; no audit union is used to route evidence.',
        ms_extension='Exact bracketed entity, BFS to h-1 entity layers; official context builder supplies incident hth-hop relationships and sources. No relation/question/gold filtering. Indexed relationship ranking and source assembly preserve official ordering and token packing; these are extensions, not native hop configurations.',
        query_state='Relationship temporary attributes are reset between queries, preserving the initial indexed attributes, to avoid upstream links attribute leaking between query orders.',
        source_limit='No expansion candidate cap. Equal total token ceiling; 50% sources / 10% reports / 40% local tables.',
        entity_linking='Native MetaQA normalized entity ID for BFS and capsules; BFS resolves this ID to the official indexed title. Stock uses its native embedding entity matcher.',
        capsule='Current deep_h5_900_3200b30 / top32 whole-capsule packing / lexbeam; same 32k budget',
        caveat='h is maximum candidate graph reach; packed evidence may omit paths. Query hop is used only to aggregate scores, never to select h.',
        plan_sha256=digest(ROOT / f'artifacts/cache/capsule_pool_width/preds_{args.split}_cap24.json'),
    ))
    print(json.dumps(dict(event='prepared', n=len(rows))), flush=True)


def setup_ms():
    os.environ['TIKTOKEN_CACHE_DIR'] = str(BASE / 'tokenizer_cache')
    import pandas as pd
    from benchmark_microsoft_graphrag import OllamaEmbedder
    from graphrag.query.structured_search.local_search.mixed_context import LocalSearchMixedContext
    from graphrag_vectors.lancedb import LanceDBVectorStore
    from graphrag.data_model.entity import Entity
    from graphrag.data_model.relationship import Relationship
    from graphrag.data_model.text_unit import TextUnit
    from graphrag.data_model.community_report import CommunityReport
    entities = pd.read_parquet(BASE / 'entities.parquet')
    relationships = pd.read_parquet(BASE / 'relationships.parquet')
    units = pd.read_parquet(BASE / 'text_units.parquet')
    membership, reports = defaultdict(list), []
    for group in json.loads((BASE / 'communities.json').read_text())['groups']:
        for name in group['nodes']:
            membership[name].append(group['id'])
        report = json.loads((BASE / 'reports' / f"{group['id']}.json").read_text())['report']
        content = report['summary'] + '\n' + '\n'.join(str(f.get('summary', '')) + '\n' + str(f.get('explanation', '')) for f in report.get('findings', []))
        reports.append(CommunityReport(id=group['id'], short_id=group['id'], title=report['title'], community_id=group['id'], summary=report['summary'], full_content=content, rank=float(report.get('rating', 1))))
    entity_models = [Entity(id=r.id, short_id=str(r.human_readable_id), title=r.title, type=r.type, description=r.description, text_unit_ids=list(r.text_unit_ids), rank=int(r.degree), community_ids=membership[r.title]) for r in entities.itertuples()]
    rel_models = [Relationship(id=r.id, short_id=str(r.human_readable_id), source=r.source, target=r.target, description=r.description, weight=float(r.weight), rank=int(r.rank), text_unit_ids=list(r.text_unit_ids)) for r in relationships.itertuples()]
    text_models = [TextUnit(id=r.id, short_id=str(r.human_readable_id), text=r.text, entity_ids=list(r.entity_ids), relationship_ids=list(r.relationship_ids)) for r in units.itertuples()]
    store = LanceDBVectorStore(db_uri=str(BASE / 'lancedb'), index_name='entity_description', vector_size=768)
    store.connect()
    builder = LocalSearchMixedContext(entities=entity_models, relationships=rel_models, text_units=text_models, community_reports=reports, entity_text_embeddings=store, text_embedder=OllamaEmbedder())
    by_name = {e.title: e for e in entity_models}
    incident, adjacency = defaultdict(list), defaultdict(set)
    for rel in rel_models:
        incident[rel.source].append(rel)
        incident[rel.target].append(rel)
        adjacency[rel.source].add(rel.target)
        adjacency[rel.target].add(rel.source)
    entity_facts = {}
    by_unit = units.set_index('id')
    for e in entities.itertuples():
        entity_facts[str(e.human_readable_id)] = [int(by_unit.loc[t].human_readable_id) for t in e.text_unit_ids[:4] if by_unit.loc[t].text in e.description]
    return builder, by_name, incident, adjacency, entity_facts, LocalSearchMixedContext


def source_context(builder, selected, incident, budget):
    """Exact upstream ranking, with incident lookup instead of full scans.

    Do not truncate candidates: this still materializes the full candidate pool.
    Only the official build_text_unit_context performs token-budget truncation.
    """
    from graphrag.query.context_builder.source_context import build_text_unit_context
    seen, infos = set(), []
    for i, e in enumerate(selected):
        rels = incident[e.title]
        rel_ids = {r.id for r in rels}
        for tid in e.text_unit_ids or []:
            if tid not in seen and tid in builder.text_units:
                unit = builder.text_units[tid]
                count = sum(rid in rel_ids for rid in unit.relationship_ids) if unit.relationship_ids else sum(bool(r.text_unit_ids and unit.id in r.text_unit_ids) for r in rels)
                infos.append((unit, i, count))
                seen.add(tid)
    infos.sort(key=lambda x: (x[1], -x[2]))
    return build_text_unit_context(text_units=[x[0] for x in infos], tokenizer=builder.tokenizer, max_context_tokens=budget, shuffle_data=False)


def indexed_filter(selected_entities, relationships, top_k_relationships=10, relationship_ranking_attribute='rank', *, incident):
    """Equivalent Microsoft relationship policy with linear mutual-link counting.

    Preserve the upstream source-first/target-second stable tie order, ranks,
    distinct mutual-neighbor counts, temporary attributes and relationship cap.
    """
    from graphrag.query.input.retrieval.relationships import sort_relationships_by_rank
    names = {e.title for e in selected_entities}
    relevant = {r.id: r for n in names for r in incident[n]}
    ordered = sorted(relevant.values(), key=lambda r: int(r.short_id))
    inside = [r for r in ordered if r.source in names and r.target in names]
    inside = sort_relationships_by_rank(inside, relationship_ranking_attribute)
    outside = [r for r in ordered if r.source in names and r.target not in names] + [r for r in ordered if r.target in names and r.source not in names]
    outside = sort_relationships_by_rank(outside, relationship_ranking_attribute)
    if len(outside) <= 1:
        return inside + outside
    links = defaultdict(set)
    for r in outside:
        if r.source not in names:
            links[r.source].add(r.target)
        else:
            links[r.target].add(r.source)
    for r in outside:
        if r.attributes is None:
            r.attributes = {}
        r.attributes['links'] = len(links[r.source if r.source not in names else r.target])
    if relationship_ranking_attribute in ('rank', 'weight'):
        outside.sort(key=lambda r: (r.attributes['links'], getattr(r, relationship_ranking_attribute)), reverse=True)
    else:
        outside.sort(key=lambda r: (r.attributes['links'], r.attributes[relationship_ranking_attribute]), reverse=True)
    return inside + outside[:top_k_relationships * len(selected_entities)]


def expanded_context(builder, selected, incident, budget):
    import graphrag.query.context_builder.local_context as local_module
    chunks, records = [], {}
    original = local_module._filter_relationships
    local_module._filter_relationships = lambda **kw: indexed_filter(**kw, incident=incident)
    try:
        parts = [
            builder._build_community_context(selected_entities=selected, max_context_tokens=int(budget * .1)),
            builder._build_local_context(selected_entities=selected, max_context_tokens=int(budget * .4), top_k_relationships=10),
            source_context(builder, selected, incident, int(budget * .5)),
        ]
    finally:
        local_module._filter_relationships = original
    for context, data in parts:
        if context.strip():
            chunks.append(context)
            records.update(data)
    return '\n\n'.join(chunks), records


def expand(seed, depth, by_name, incident, adjacency, *, audit=True):
    names, seen, frontier = [seed], {seed}, [seed]
    layers = [1]
    examined = 0
    for _ in range(depth - 1):
        nxt = set()
        for name in frontier:
            examined += len(incident[name])
            nxt.update(adjacency[name])
        nxt.difference_update(seen)
        frontier = sorted(nxt)  # stable BFS layer order, no gold or relation rank
        seen.update(frontier)
        names.extend(frontier)
        layers.append(len(frontier))
    candidate_facts = {r.id for n in names for r in incident[n]} if audit else None
    return [by_name[n] for n in names], dict(entity_layers=layers, expanded_entities=len(names), candidate_facts=len(candidate_facts) if candidate_facts is not None else None, adjacency_visits=examined)


def evidence(records, entity_facts):
    allowed = set()
    for key in ('relationships', 'sources'):
        frame = records.get(key)
        if frame is not None and not frame.empty:
            if 'in_context' in frame:
                frame = frame[frame['in_context']]
            allowed.update(int(v) for v in frame['id'])
    frame = records.get('entities')
    if frame is not None and not frame.empty:
        if 'in_context' in frame:
            frame = frame[frame['in_context']]
        for value in frame['id']:
            allowed.update(entity_facts[str(value)])
    return sorted(allowed)


def microsoft(args):
    logging.getLogger('graphrag').setLevel(logging.ERROR)
    builder, by_name, incident, adjacency, entity_facts, cls = setup_ms()
    initial_attributes = {r.id: dict(r.attributes) if r.attributes else None for r in builder.relationships.values()}
    dump(args.output / 'ms_implementation.json', dict(version=importlib.metadata.version('graphrag'), sha256=digest(Path(inspect.getfile(cls))), source=str(inspect.getfile(cls)), source_index='Incident relationship map, linear mutual-link counting; source and relationship ordering checked against upstream'))
    rows = json.loads((args.output / 'samples.json').read_text())
    from src.adapters.datasets.metaqa import _entity_id
    def canonical_seed(question):
        name = re.search(r'\[([^]]+)\]', question).group(1)
        return builder.entities[_entity_id(name)].title
    path = args.output / 'ms_records.jsonl'
    completed = {(r['id'], r['approach']) for r in [json.loads(l) for l in path.read_text().splitlines()] } if path.exists() else set()
    modes = args.modes.split(',')
    # The source assembly optimization must be byte-identical to upstream.
    check_rows = [next(r for r in rows if r['hop'] == h) for h in (1, 2, 3)]
    for row in check_rows:
        seed = canonical_seed(row['question'])
        selected = [by_name[seed]]
        fast = source_context(builder, selected, incident, args.budget // 2)
        slow = builder._build_text_unit_context(selected_entities=selected, max_context_tokens=args.budget // 2)
        assert fast[0] == slow[0]
        assert fast[1]['sources'].equals(slow[1]['sources'])
    dump(args.output / 'source_parity.json', dict(passed=True, n=len(check_rows)))
    if 'stock' in modes:
        builder.build_context('What information concerns Moontide?', max_context_tokens=args.budget, text_unit_prop=.5, community_prop=.1, top_k_mapped_entities=10, top_k_relationships=10)
    with path.open('a', encoding='utf8') as handle:
        for i, sample in enumerate(rows):
            seed = canonical_seed(sample['question'])
            # Rotate order to reduce systematic warm-order effects.
            ordered = modes[i % len(modes):] + modes[:i % len(modes)]
            for mode in ordered:
                approach = 'ms_stock' if mode == 'stock' else f'ms_bfs_h{mode}'
                if (sample['id'], approach) in completed:
                    continue
                for rel in builder.relationships.values():
                    rel.attributes = dict(initial_attributes[rel.id]) if initial_attributes[rel.id] else None
                start = time.perf_counter()
                if mode == 'stock':
                    result = builder.build_context(sample['question'], max_context_tokens=args.budget, text_unit_prop=.5, community_prop=.1, top_k_mapped_entities=10, top_k_relationships=10)
                    context, records = result.context_chunks, result.context_records
                    stats = dict(expanded_entities=None, candidate_facts=None, entity_layers=None, adjacency_visits=None)
                else:
                    selected, stats = expand(seed, int(mode), by_name, incident, adjacency, audit=False)
                    context, records = expanded_context(builder, selected, incident, args.budget)
                allowed = evidence(records, entity_facts)
                elapsed = (time.perf_counter() - start) * 1000
                audit_start = time.perf_counter()
                if mode != 'stock':
                    stats['candidate_facts'] = len({rel.id for e in selected for rel in incident[e.title]})
                audit_ms = (time.perf_counter() - audit_start) * 1000
                rec = dict(id=sample['id'], hop=sample['hop'], approach=approach, retrieval_ms=elapsed, audit_ms=audit_ms, selected_facts=len(allowed), allowed_fact_indexes=allowed, context_tokens=builder.tokenizer.num_tokens(context), returned_rows={k: len(v) for k, v in records.items()}, context_sha256=hashlib.sha256(context.encode()).hexdigest(), **stats)
                handle.write(json.dumps(rec) + '\n')
                handle.flush()
                print(json.dumps(dict(event='ms_query', completed=i+1, total=len(rows), approach=approach, ms=round(elapsed, 2), candidates=stats['candidate_facts'])), flush=True)


def evaluate(args):
    import numpy as np
    from capsule_3hop_campaign import load_common, run_reader
    from capsule_generation_ablation import execute, score, index_build
    from score_microsoft_comparison import pack_capsules
    from src.adapters.datasets.metaqa import _entity_id
    samples = json.loads((args.output / 'samples.json').read_text())
    protocol = json.loads((args.output / 'protocol.json').read_text())
    ms_rows = [json.loads(line) for line in (args.output / 'ms_records.jsonl').read_text().splitlines()]
    expected = {(r['id'], 'ms_stock' if mode == 'stock' else f'ms_bfs_h{mode}') for r in samples for mode in protocol.get('search_modes', args.modes.split(','))}
    actual = {(r['id'], r['approach']) for r in ms_rows}
    assert len(ms_rows) == len(actual) and actual == expected, 'Incomplete or duplicate Microsoft matrix'
    by_id = {r['id']: r for r in samples}
    plans = json.loads((ROOT / f'artifacts/cache/capsule_pool_width/preds_{args.split}_cap24.json').read_text())['rows']
    graph, costs, header = load_common(DATA)
    edge_ids = list(graph.edges)
    # Explicitly verify exported positional IDs are the current graph edge order.
    import pandas as pd
    exported = pd.read_parquet(BASE / 'relationships.parquet')
    assert exported['id'].tolist() == edge_ids
    result = pickle.loads((ROOT / 'artifacts/cache/capsule_size_study/build_deep_h5_900_3200b30_42.pkl').read_bytes())
    index = index_build(result)
    records = []
    for r in ms_rows:
        allowed = {edge_ids[i] for i in r.pop('allowed_fact_indexes')}
        sample = by_id[r['id']]
        seed = _entity_id(re.search(r'\[([^]]+)\]', sample['question']).group(1))
        start = time.perf_counter()
        pred = run_reader('lexbeam', graph, seed, plans[r['id']]['plan'], allowed, sample['question'], None)
        reader_ms = (time.perf_counter() - start) * 1000
        gold = {_entity_id(a) for a in sample['answers']}
        strict = execute(graph, seed, plans[r['id']]['plan'], allowed)[0] if plans[r['id']]['plan'] else set()
        records.append(dict(**r, reader_ms=reader_ms, total_ms=r['retrieval_ms']+reader_ms, f1=score(pred[0], gold)['f1'], em=score(pred[0], gold)['em'], strict_f1=score(strict, gold)['f1'], overflow=bool(pred[1])))
    for sample in samples:
        seed = _entity_id(re.search(r'\[([^]]+)\]', sample['question']).group(1))
        start = time.perf_counter()
        pool = index.exact_seed_candidates(seed_node_ids=[seed], limit=32, query_vector=[])
        allowed, tokens = pack_capsules(pool, costs, args.budget, header)
        retrieval_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        pred = run_reader('lexbeam', graph, seed, plans[sample['id']]['plan'], allowed, sample['question'], None)
        reader_ms = (time.perf_counter() - start) * 1000
        gold = {_entity_id(a) for a in sample['answers']}
        strict = execute(graph, seed, plans[sample['id']]['plan'], allowed)[0] if plans[sample['id']]['plan'] else set()
        records.append(dict(id=sample['id'], hop=sample['hop'], approach='capsule_current', retrieval_ms=retrieval_ms, reader_ms=reader_ms, total_ms=retrieval_ms+reader_ms, selected_facts=len(allowed), context_tokens=tokens, expanded_entities=len(set().union(*(c.capsule.node_ids for c in pool))) if pool else 0, candidate_facts=len(set().union(*(c.capsule.edge_ids for c in pool))) if pool else 0, f1=score(pred[0], gold)['f1'], em=score(pred[0], gold)['em'], strict_f1=score(strict, gold)['f1'], overflow=bool(pred[1])))
    groups = defaultdict(list)
    for r in records:
        groups[r['approach'], 0].append(r)
        groups[r['approach'], r['hop']].append(r)
    summary = []
    for (approach, hop), group in sorted(groups.items()):
        row = dict(approach=approach, hop=hop, n=len(group))
        for k in ('f1', 'em', 'strict_f1', 'selected_facts', 'context_tokens', 'overflow'):
            row[k] = float(np.mean([r[k] for r in group]))
        for k in ('retrieval_ms', 'reader_ms', 'total_ms'):
            for p in (50, 95):
                row[f'{k}_p{p}'] = float(np.percentile([r[k] for r in group], p))
        for k in ('expanded_entities', 'candidate_facts'):
            values = [r[k] for r in group if r.get(k) is not None]
            row[k + '_mean'] = float(np.mean(values)) if values else None
        summary.append(row)
    dump(args.output / 'results.json', dict(protocol=json.loads((args.output / 'protocol.json').read_text()), summary=summary, rows=records))
    for row in summary:
        print(json.dumps(row), flush=True)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--stage', choices=['prepare', 'microsoft', 'evaluate'], required=True)
    parser.add_argument('--split', choices=['dev', 'test'], default='test')
    parser.add_argument('--budget', type=int, default=32000)
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--per-hop', type=int)
    parser.add_argument('--modes', default='1,2,3')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.stage != 'prepare':
        protocol = json.loads((args.output / 'protocol.json').read_text())
        assert args.split == protocol['split'] and args.budget == protocol['budget'], 'Prepared protocol mismatch'
    {'prepare': prepare, 'microsoft': microsoft, 'evaluate': evaluate}[args.stage](args)


if __name__ == '__main__':
    main()
