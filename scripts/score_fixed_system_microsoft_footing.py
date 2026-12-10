"""Score the FIXED system (cap-24 plans + graceful reader) on the exact
MS-GraphRAG comparison footing: same radius3_boundary30 delivery arm, same
stock top-32 pool, same token-12,000 whole-capsule packing, same metric
definitions as scripts/score_microsoft_comparison.py.

Only two things differ from the original capsule arm:
  1. planner candidate cap 13 -> 24 (dev-selected, no retrain)
  2. reader: GRAG-style graceful route-all instead of execute() returning
     the empty set on a null plan
Delivery code is reused verbatim from score_microsoft_comparison so the new
row is comparable to microsoft_standard/anchored and the original capsule rows.
Appends to artifacts/cache/microsoft_graphrag/fixed_system_metrics.json.
"""
from __future__ import annotations
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import capsule_pool_width_experiment as pw
from capsule_generation_ablation import execute, index_build, score, write
from capsule_size_study import PRIOR, TOKEN_BUDGET
from score_microsoft_comparison import pack_capsules, presence
from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig, _entity_id
from src.optimized_grag.graph import LocalGraph

OUT = ROOT / 'artifacts/cache/microsoft_graphrag'


def main():
    data_root = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')
    samples = json.loads((OUT / 'samples.json').read_text(encoding='utf8'))
    token_info = json.loads((OUT / 'fact_tokens.json').read_text(encoding='utf8'))
    plans24 = json.loads((ROOT / 'artifacts/cache/capsule_pool_width/preds_test_cap24.json')
                         .read_text(encoding='utf8'))['rows']

    bundle = MetaQADatasetAdapter(MetaQADatasetConfig(root=data_root)).load(limit_eval_samples=1)
    graph = LocalGraph.from_nodes_edges(nodes=bundle.graph_nodes, edges=bundle.graph_edges)
    edges = list(bundle.graph_edges)
    edge_ids = [e.id for e in edges]
    counts = dict(zip(edge_ids, token_info['counts']))
    header = token_info['header_tokens']

    saved = __import__('pickle').loads((PRIOR / 'build_radius3_boundary30_42.pkl').read_bytes())
    index = index_build(saved)
    rel_map = {c.id: {graph.edges[e].type for e in c.edge_ids} for c in saved.capsules}
    names = {n.id: str(n.properties.get('name') or n.id) for n in bundle.graph_nodes}
    lines = {e.id: f"{i}|{names.get(e.source_id, e.source_id)} {e.type.replace('_',' ').lower()} "
                    f"{names.get(e.target_id, e.target_id)}.\n"
             for i, e in enumerate(edges)}

    import time
    records = []
    for sample in samples:
        seed = _entity_id(re.search(r'\[([^]]+)\]', sample['question']).group(1))
        gold = {_entity_id(a) for a in sample['answers']}
        plan = plans24[sample['id']]['plan']

        start = time.perf_counter()
        candidates = index.exact_seed_candidates(seed_node_ids=[seed], limit=32, query_vector=[])
        allowed, tokens = pack_capsules(candidates, counts, TOKEN_BUDGET, header)
        retrieval_ms = 1000 * (time.perf_counter() - start)

        supported, _, _, trunc = execute(graph, seed, sample['scoring_only_plan'], allowed)
        assert not trunc
        # FIXED reader: cap-24 plan when present; graceful route-all when null.
        predicted = pw.graceful_execute(graph, seed, plan, allowed)
        coverage = score(supported, gold)
        reader = score(predicted, gold)
        recall, complete = presence(context_of(names, lines, allowed), sample['answers'])
        records.append(dict(id=sample['id'], hop=sample['hop'], approach='capsule_fixed_cap24_graceful',
            retrieval_ms=retrieval_ms, context_tokens=tokens, selected_facts=len(allowed),
            answer_presence_recall=recall, all_answers_present=complete,
            explicit_path_recall=coverage['recall'],
            complete_explicit_path=coverage['complete_endpoint_coverage'],
            reader_em=reader['em'], reader_f1=reader['f1']))

    by = defaultdict(list)
    for r in records:
        by[0].append(r); by[r['hop']].append(r)
    summary = []
    for hop, group in sorted(by.items()):
        s = dict(approach='capsule_fixed_cap24_graceful', hop=hop, n=len(group))
        for f in ('answer_presence_recall', 'all_answers_present', 'explicit_path_recall',
                   'complete_explicit_path', 'selected_facts', 'context_tokens', 'reader_em', 'reader_f1'):
            s[f] = float(np.mean([r[f] for r in group]))
        s['retrieval_p50_ms'] = float(np.percentile([r['retrieval_ms'] for r in group], 50))
        s['retrieval_p95_ms'] = float(np.percentile([r['retrieval_ms'] for r in group], 95))
        summary.append(s)
    write(OUT / 'fixed_system_metrics.json', dict(
        protocol=json.loads((OUT / 'query_results.json').read_text())['protocol'],
        note='Same delivery arm + token-12000 packing + metric definitions as comparison_metrics.json; '
             'only the planner cap (24) and reader (graceful route-all) differ. Plans are the cap-24 '
             'dev-selected test read.',
        summary=summary, rows=records))
    print(json.dumps(summary, indent=1))


def context_of(names, lines, allowed):
    """Byte-identical context serialization to score_microsoft_comparison (capsule stage)."""
    return '-----Sources-----\nid|text\n' + ''.join(lines[e] for e in sorted(allowed))


if __name__ == '__main__':
    main()
