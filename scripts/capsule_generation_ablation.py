"""Capsule construction diagnostic with a frozen trained LAYA planner.

No generator, gold-directed construction, semantic embeddings, portals or R-GCN.
The stock exact-seed capsule route is held fixed. See the generated protocol.
"""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, replace
import gc
import hashlib
import json
from pathlib import Path
import pickle
import inspect
import random
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig, _entity_id, _find_metaqa_file
from src.optimized_grag.graph import LocalGraph
from src.optimized_grag.models.structural import FeatureStructuralEncoder
from src.optimized_grag.partitioning.anchors import AnchorSelector, AnchorSelectorConfig
from src.optimized_grag.partitioning.capsule_builder import CapsuleBuilder
from src.optimized_grag.partitioning.pipeline import CapsuleConstructionPipeline
from src.optimized_grag.partitioning.types import Region
from src.optimized_grag.profiles import general_framework_config
from src.optimized_grag.retrieval.capsule_index import CapsuleIndex


@dataclass(frozen=True)
class Variant:
    name: str
    algorithm: str = 'bounded'
    resolution: float = 1.0
    anchors: str = 'betweenness_coverage'
    hops: int = 2
    nodes: int = 250
    edges: int = 900
    boundary_allowance: float = .15
    balanced: bool = True


VARIANTS = [Variant('reference'), Variant('louvain', 'louvain'),
    Variant('louvain_r05', 'louvain', .5), Variant('louvain_r2', 'louvain', 2),
    Variant('label_propagation', 'label_propagation'),
    Variant('degree_anchor', anchors='degree'), Variant('radius1', hops=1),
    Variant('radius3', hops=3), Variant('small', nodes=125, edges=450),
    Variant('large', nodes=500, edges=1800),
    Variant('boundary0', boundary_allowance=0), Variant('boundary30', boundary_allowance=.30),
    Variant('ordinary_bfs', balanced=False), Variant('louvain_degree', 'louvain', anchors='degree'),
    Variant('louvain_radius3', 'louvain', hops=3),
    Variant('radius3_boundary30', hops=3, boundary_allowance=.30)]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding='utf8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class OrdinaryBFS(CapsuleBuilder):
    def _ranked_neighbors(self, graph, node_id, region_nodes, hubs, covered_node_ids=None):
        return [(0., n, e.id) for n, e in sorted(graph.neighbors(node_id), key=lambda pair: (
            pair[0] in (covered_node_ids or ()), pair[0] not in region_nodes,
            -hubs.betweenness.get(pair[0], 0), hubs.degrees.get(pair[0], 0), pair[0], pair[1].id))]


def bounded_communities(graph, communities, cap):
    """Disjoint connected BFS pieces; never pull a node across its community."""
    result = []
    for community in sorted(communities, key=lambda c: min(c)):
        remaining = set(community)
        for start in sorted(remaining, key=lambda n: (-graph.degree(n), n)):
            if start not in remaining:
                continue
            selected, queue = {start}, deque([start])
            remaining.remove(start)
            while queue and len(selected) < cap:
                for node, _ in graph.neighbors(queue.popleft()):
                    if node in remaining and len(selected) < cap:
                        remaining.remove(node); selected.add(node); queue.append(node)
            result.append(Region(f'community:{len(result)}', selected))
    return result


def community_regions(graph, variant, seed):
    import networkx as nx
    net = nx.Graph()
    net.add_nodes_from(sorted(graph.nodes))
    # Unweighted undirected simple projection; original directed typed edges
    # remain intact for capsule growth and query execution.
    net.add_edges_from(sorted({tuple(sorted((e.source_id, e.target_id)))
                              for e in graph.edges.values() if e.source_id != e.target_id}))
    if variant.algorithm == 'louvain':
        communities = nx.community.louvain_communities(net, seed=seed, resolution=variant.resolution)
    else:
        communities = nx.community.asyn_lpa_communities(net, seed=seed)
    return bounded_communities(graph, communities, 1000)


class FixedRegions:
    def __init__(self, regions): self.regions = regions
    def partition(self, graph): return self.regions


def build(graph, variant, seed, region_cache=None):
    config = replace(general_framework_config(), max_hops=variant.hops,
        max_capsule_nodes=variant.nodes, max_capsule_edges=variant.edges,
        max_overlap_ratio=variant.boundary_allowance, partition_seed=seed,
        semantic_routing=False, retrieval_scope='capsules')
    pipeline = CapsuleConstructionPipeline(config=config)
    # Hold the SAME betweenness computation for degree-only anchor ablation.
    pipeline.anchor_selector = AnchorSelector(AnchorSelectorConfig(5, variant.anchors))
    if not variant.balanced:
        pipeline.builder = OrdinaryBFS(pipeline.builder.config)
    if variant.algorithm != 'bounded':
        key = (variant.algorithm, variant.resolution, seed)
        if region_cache is None or key not in region_cache:
            regions = community_regions(graph, variant, seed)
            if region_cache is not None: region_cache[key] = regions
        else: regions = region_cache[key]
        pipeline.partitioner = FixedRegions(regions)
    result = pipeline.build(graph)
    for capsule in result.capsules:
        assert len(capsule.node_ids) <= variant.nodes
        assert len(capsule.edge_ids) <= variant.edges
        assert capsule.edge_ids <= graph.edges.keys()
        seen, queue = {capsule.anchor_id}, [capsule.anchor_id]
        while queue:
            for n, e in graph.neighbors(queue.pop()):
                if e.id in capsule.edge_ids and n not in seen:
                    seen.add(n); queue.append(n)
        assert seen == capsule.node_ids
    return result


class NoEmbeddings:
    def embed_documents(self, texts): raise AssertionError('Semantic routing disabled')


def index_build(result):
    index = CapsuleIndex(structural_encoder=FeatureStructuralEncoder())
    index.build(capsules=result.capsules, embedding_adapter=NoEmbeddings(),
                supergraph=result.supergraph, semantic_routing=False)
    return index


def allowed_edges(candidates, mode, edge_budget=1000):
    if mode == 'top8':
        return set().union(*(c.capsule.edge_ids for c in candidates[:8])) if candidates else set()
    # Whole capsules only. Greedy skip of capsules exceeding remaining budget;
    # fixed ranked top-32 pool. No annotation/path-aware edge pruning.
    allowed = set()
    for c in candidates:
        proposed = allowed | c.capsule.edge_ids
        if len(proposed) <= edge_budget:
            allowed = proposed
    assert len(allowed) <= edge_budget
    return allowed


def execute(graph, seed, plan, allowed, max_visits=5000):
    """Traverse ONLY allowed facts. Count inspected original adjacency too."""
    frontier = {seed: [()]}
    allowed_visits = scanned = 0
    for relation, direction in plan or ():
        after = {}
        for node, witnesses in sorted(frontier.items()):
            for used in witnesses:
                for target, edge in graph.neighbors(node, direction=direction):
                    scanned += 1
                    if edge.id not in allowed or edge.type != relation.upper(): continue
                    allowed_visits += 1
                    if allowed_visits > max_visits:
                        # No intermediate-hop node is a valid final endpoint.
                        return set(), allowed_visits, scanned, True
                    if edge.id in used: continue
                    bucket = after.setdefault(target, [])
                    if len(bucket) < 2 and all(w[-1] != edge.id for w in bucket):
                        bucket.append((*used, edge.id))
        frontier = after
    return (set(frontier) if plan else set()), allowed_visits, scanned, False


def score(predicted, gold):
    correct = len(predicted & gold)
    p = correct / len(predicted) if predicted else 0.
    r = correct / len(gold) if gold else float(not predicted)
    return dict(em=float(predicted == gold), f1=2*p*r/(p+r) if p+r else 0.,
                recall=r, complete_endpoint_coverage=float(gold <= predicted))


def samples(data, split, n, seed, excluded_ids=frozenset()):
    from src.adapters.datasets.metaqa_schema import directed_relations
    result = []
    for hop in (1, 2, 3):
        path = _find_metaqa_file(data, f'{hop}-hop', 'vanilla', f'qa_{split}.txt')
        type_path = _find_metaqa_file(data, f'{hop}-hop', f'qa_{split}_qtype.txt')
        annotations = type_path.read_text(encoding='utf8').splitlines()
        rows = []
        for i, line in enumerate(path.read_text(encoding='utf8').splitlines()):
            if '\t' not in line: continue
            q, answers = line.split('\t', 1)
            rows.append(dict(id=f'metaqa:{hop}-hop:vanilla:{split}:{i}', hop=hop,
                             question=q, answers=answers.split('|'),
                             scoring_only_plan=directed_relations(annotations[i])))
        rows=[r for r in rows if r['id'] not in excluded_ids]
        chosen = random.Random(seed+hop).sample(rows, n)
        result.extend(chosen)
    return result


def plans_for(rows, args):
    cache = args.output / 'plans.json'
    signature = dict(checkpoint=sha(args.checkpoint), base=sha(args.base/'model.safetensors'),
                     planner_sources={p:sha(ROOT/'scripts'/p) for p in ('laya_followup.py','laya_followup_qa.py','laya_path_pilot.py')},
                     base_revision='246177e5cb70334c9831c0730864a93c836aac8f',
                     questions=hashlib.sha256(json.dumps([(r['id'], r['question']) for r in rows]).encode()).hexdigest())
    if cache.exists():
        saved = json.loads(cache.read_text())
        if saved['signature'] == signature: return saved
    import torch
    import laya_followup as followup
    from laya_followup_qa import DynamicPlanner
    torch.set_num_threads(4)
    # The SDK can repair tokenizer files. Copy small configs to a task-owned
    # directory while linking the large immutable model file.
    import shutil
    base = args.output / 'base'
    base.mkdir(parents=True, exist_ok=True)
    for path in args.base.rglob('*'):
        if not path.is_file(): continue
        target = base / path.relative_to(args.base)
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists(): continue
        if path.suffix in ('.safetensors', '.bin', '.pt'):
            try: target.hardlink_to(path)
            except OSError: shutil.copy2(path, target)
        else: shutil.copy2(path, target)
    kb = followup.NativeKB(next(args.data.rglob('kb.txt')), allow_repeated_relations=True)
    model, tok, _ = followup.load(base, training=False)
    followup.restore(model, args.checkpoint)
    followup.merge_adapters(model)
    model.to(dtype=torch.bfloat16).eval()
    planner = DynamicPlanner(model, tok, kb, torch.bfloat16)
    predictions = {}
    for i, row in enumerate(rows):
        begin = time.perf_counter()
        chosen = planner.predict(row['question'])
        predictions[row['id']] = dict(plan=chosen[0][0] if chosen else None,
            confidence=chosen[0][1] if chosen else None, ms=(time.perf_counter()-begin)*1000)
        if i % 100 == 0: print(json.dumps(dict(event='plans', completed=i, total=len(rows))), flush=True)
    saved = dict(signature=signature, rows=predictions)
    write(cache, saved)
    del planner, model; gc.collect(); torch.cuda.empty_cache()
    return saved


def evaluate(graph, index, rows, predictions, variant, seed, split, out):
    records = []
    for row in rows:
        match = re.search(r'\[([^]]+)\]', row['question'])
        seed_id = _entity_id(match.group(1)) if match else ''
        plan = predictions[row['id']]['plan']
        gold = {_entity_id(a) for a in row['answers']}
        start = time.perf_counter()
        ranked = index.exact_seed_candidates(seed_node_ids=[seed_id], limit=32, query_vector=[])
        route_ms = (time.perf_counter()-start)*1000
        for mode in ('top8', 'edge1000'):
            start = time.perf_counter()
            allowed = allowed_edges(ranked, mode)
            predicted, visits, scanned, truncated = execute(graph, seed_id, plan, allowed)
            query_ms=route_ms+(time.perf_counter()-start)*1000
            # Annotation never enters construction, ranking, selection, output
            # predictions or latency. This extra execution is SCORING ONLY.
            supported,_,_,support_truncated=execute(graph,seed_id,row['scoring_only_plan'],allowed)
            support_score=score(supported,gold)
            records.append(dict(id=row['id'], hop=row['hop'], split=split, variant=variant.name,
                seed=seed, budget=mode, **score(predicted, gold), selected_edges=len(allowed),
                allowed_edge_visits=visits, adjacency_entries_scanned=scanned, truncated=truncated,
                query_ms=query_ms, annotated_support_recall=support_score['recall'],
                annotated_complete_support=support_score['complete_endpoint_coverage'],support_truncated=support_truncated,
                fixed_planner_ms=predictions[row['id']]['ms'], abstained=plan is None))
    path = out / f'{split}_{variant.name}_{seed}.jsonl'
    path.write_text(''.join(json.dumps(r)+'\n' for r in records), encoding='utf8')
    return records


def aggregate(records):
    import numpy as np
    return {k: float(np.mean([r[k] for r in records])) for k in
        ('em', 'f1', 'recall', 'complete_endpoint_coverage', 'selected_edges',
         'allowed_edge_visits', 'adjacency_entries_scanned', 'query_ms', 'fixed_planner_ms', 'abstained',
         'annotated_support_recall','annotated_complete_support')} | {
        'query_p50_ms': float(np.percentile([r['query_ms'] for r in records], 50)),
        'query_p95_ms': float(np.percentile([r['query_ms'] for r in records], 95)), 'n_observations': len(records)}


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--data', type=Path, default=Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa'))
    existing = Path('C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/t3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup')
    ap.add_argument('--base', type=Path, default=existing/'base')
    ap.add_argument('--checkpoint', type=Path, default=existing/'run/adapter_best.safetensors')
    ap.add_argument('--output', type=Path, default=ROOT/'artifacts/cache/capsule_generation')
    ap.add_argument('--questions', type=int, default=100)
    ap.add_argument('--seeds', nargs='+', type=int, default=[42, 43, 44])
    ap.add_argument('--variants', nargs='+', default=[v.name for v in VARIANTS])
    ap.add_argument('--history-audit', type=Path,default=ROOT/'docs/capsule_generation_history_audit.json',
        help='Versioned historical-ID exclusion audit; exact IDs are excluded before TEST sampling')
    ap.add_argument('--seal-task-caches', action='store_true',
        help='One-time validation/signing of caches created by this task before signature support; never use for unknown caches')
    args = ap.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    audit_path=args.history_audit
    if not audit_path.exists():
        raise RuntimeError('Missing history audit; supply --history-audit after auditing prior evaluation IDs')
    historical=json.loads(audit_path.read_text())
    excluded=set(historical['historical_ids'])
    dev = samples(args.data, 'dev', args.questions, 61226)
    test = samples(args.data, 'test', args.questions, 6122600,excluded)
    protocol = dict(schema=1, variants=[asdict(v) for v in VARIANTS if v.name in args.variants],
        construction_seeds=args.seeds, dev_ids=[r['id'] for r in dev], test_ids=[r['id'] for r in test],
        sample_uniqueness=dict(dev_unique_ids=len({r['id'] for r in dev}),
            test_unique_ids=len({r['id'] for r in test}),
            dev_unique_casefolded_questions=len({r['question'].casefold() for r in dev}),
            test_unique_casefolded_questions=len({r['question'].casefold() for r in test}),
            shared_casefolded_questions=len({r['question'].casefold() for r in dev} & {r['question'].casefold() for r in test})),
        historical_exclusion=dict(audit_sha256=sha(audit_path),distinct_historical_ids=len(excluded),
            excluded_ids_sha256=hashlib.sha256(json.dumps(sorted(excluded)).encode()).hexdigest(),
            final_test_overlap=sorted(excluded & {r['id'] for r in test}),
            dev_overlap=sorted(excluded & {r['id'] for r in dev}),
            scope=historical['scope']),
        questions_per_hop=args.questions, checkpoint_sha256=sha(args.checkpoint), kb_sha256=sha(next(args.data.rglob('kb.txt'))),
        source_sha256=sha(Path(__file__)),
        source_fingerprints={str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src/optimized_grag/partitioning').glob('*.py'))},
        data_fingerprints={str(p):sha(p) for hop in (1,2,3) for split in ('dev','test')
            for p in (_find_metaqa_file(args.data,f'{hop}-hop','vanilla',f'qa_{split}.txt'),
                      _find_metaqa_file(args.data,f'{hop}-hop',f'qa_{split}_qtype.txt'))},
        planner='trained adapter_best BF16 LAYA; cached question-only predictions',
        routing='stock CapsuleIndex.exact_seed_candidates, no semantic/RGCN, top-32 pool',
        budgets=['top8 capsules', '1000 unique edges; greedy whole-capsule selection from top32'],
        abstention='empty answer, no fallback for every variant',
        execution='only selected capsule facts; max5000 eligible visits, max2 fact-distinct witnesses per endpoint',
        scope='native symbolic construction diagnostic, not LLM or production semantic-router QA',
        selection='DEV mean F1 over seeds/hops for top8; select best algorithm, best parameter and highest quality overall plus reference; TEST once',
        timing='routing+union+restricted execution; fixed cached LAYA inference reported separately; build includes invariant validation; graph loading excluded',
        limitations=['DEV previously used in LAYA model development; diagnostic not fresh model validation',
            'TEST exact IDs exclude available audited historical evaluations; unavailable histories and duplicate wording are not excluded',
            '1000-edge budget is a cap; indivisible capsules can leave unused capacity',
            'Exact entity linking from bracketed question; no semantic embeddings or LLM',
            'Community projection unweighted simple undirected; original facts preserved',
            'Annotated support is endpoint coverage along the annotated directed path; not retention of all alternative witness paths'])
    previous_protocol=json.loads((args.output/'protocol.json').read_text()) if (args.output/'protocol.json').exists() else None
    if args.seal_task_caches:
        assert previous_protocol is not None and previous_protocol['kb_sha256']==protocol['kb_sha256']
        assert previous_protocol['variants']==protocol['variants']
        write(args.output/'initial_build_protocol.json',previous_protocol)
    write(args.output/'protocol.json', protocol)  # Freeze before any answer scoring.
    predictions = plans_for(dev+test, args)
    bundle = MetaQADatasetAdapter(MetaQADatasetConfig(root=args.data)).load(limit_eval_samples=1)
    graph = LocalGraph.from_nodes_edges(bundle.graph_nodes, bundle.graph_edges)
    del bundle; gc.collect()
    print(json.dumps(dict(event='graph', nodes=len(graph.nodes), edges=len(graph.edges))), flush=True)
    builds, records, region_cache = [], [], {}
    variants = [v for v in VARIANTS if v.name in args.variants]
    for v in variants:
        for seed in args.seeds:
            cache = args.output/f'build_{v.name}_{seed}.pkl'
            meta_path = args.output/f'build_{v.name}_{seed}.json'
            cache_signature=dict(kb_sha256=protocol['kb_sha256'],variant=asdict(v),seed=seed,
                partition_sources=protocol['source_fingerprints'],
                construction_code=hashlib.sha256(''.join(inspect.getsource(x) for x in
                    (OrdinaryBFS,bounded_communities,community_regions,FixedRegions,build)).encode()).hexdigest())
            if cache.exists() and meta_path.exists():
                meta=json.loads(meta_path.read_text())
                if args.seal_task_caches and 'cache_signature' not in meta:
                    # These files were created by the immediately preceding
                    # known task run, not arbitrary imported pickle caches.
                    with cache.open('rb') as f: result=pickle.load(f)
                    for capsule in result.capsules:
                        assert capsule.node_ids <= graph.nodes.keys() and capsule.edge_ids <= graph.edges.keys()
                        assert len(capsule.node_ids)<=v.nodes and len(capsule.edge_ids)<=v.edges
                        assert all((graph.edges[e].source_id in capsule.node_ids and graph.edges[e].target_id in capsule.node_ids) for e in capsule.edge_ids)
                    assert meta['variant']==v.name and meta['seed']==seed and meta['capsules']==len(result.capsules)
                    assert meta['edge_memberships']==sum(len(c.edge_ids) for c in result.capsules)
                    meta.update(cache_signature=cache_signature, pickle_sha256=sha(cache),
                        provenance='Known initial task-generated build; graph/config/membership validated and signed after construction')
                    write(meta_path,meta);del result
                if meta.get('cache_signature')!=cache_signature or meta.get('pickle_sha256')!=sha(cache):
                    raise RuntimeError(f'Stale or unbound build cache: {cache}; use a new --output directory')
                with cache.open('rb') as f: result = pickle.load(f)
            else:
                start = time.perf_counter(); result = build(graph, v, seed, region_cache)
                elapsed = time.perf_counter()-start
                unique_edges = set().union(*(c.edge_ids for c in result.capsules))
                membership_edges = sum(len(c.edge_ids) for c in result.capsules)
                meta = dict(variant=v.name, seed=seed, seconds=elapsed, capsules=len(result.capsules),
                    regions=len(result.regions), node_coverage=result.metadata['node_coverage_rate'],
                    edge_coverage=len(unique_edges)/len(graph.edges), edge_memberships=membership_edges,
                    edge_duplication=membership_edges/max(1,len(unique_edges)),
                    node_memberships=sum(len(c.node_ids) for c in result.capsules),
                    coverage_fallback_capsules=result.metadata['coverage_capsule_count'])
                with cache.open('wb') as f: pickle.dump(result,f)
                meta['pickle_bytes'] = cache.stat().st_size
                meta.update(cache_signature=cache_signature,pickle_sha256=sha(cache),provenance='Signed at creation')
                write(meta_path, meta)
            builds.append(meta)
            index = index_build(result)
            records.extend(evaluate(graph,index,dev,predictions['rows'],v,seed,'dev',args.output))
            print(json.dumps(dict(event='dev', **meta)), flush=True)
            del result, index; gc.collect()
    summary = {v.name: {b: aggregate([r for r in records if r['variant']==v.name and r['budget']==b])
                      for b in ('top8','edge1000')} for v in variants}
    algorithms = [v for v in variants if v.algorithm != 'bounded' and v.name not in ('louvain_degree','louvain_radius3')]
    parameters = [v for v in variants if v.algorithm == 'bounded' and v.name != 'reference']
    best = lambda vs: max(vs, key=lambda v: (summary[v.name]['top8']['f1'], -summary[v.name]['top8']['selected_edges'],v.name)).name
    finalists = list(dict.fromkeys(['reference',best(algorithms or variants),best(parameters or variants),best(variants)]))
    write(args.output/'selection.json', dict(finalists=finalists, dev=summary))
    test_records=[]
    for name in finalists:
        v=next(v for v in variants if v.name==name)
        for seed in args.seeds:
            with (args.output/f'build_{name}_{seed}.pkl').open('rb') as f: result=pickle.load(f)
            index=index_build(result)
            test_records.extend(evaluate(graph,index,test,predictions['rows'],v,seed,'test',args.output))
            del index,result;gc.collect()
        print(json.dumps(dict(event='test', variant=name)),flush=True)
    import platform, networkx, numpy
    write(args.output/'results.json', dict(protocol=protocol, environment=dict(python=sys.version,platform=platform.platform(),
        networkx=networkx.__version__,numpy=numpy.__version__),graph=dict(nodes=len(graph.nodes),edges=len(graph.edges)),
        builds=builds,dev=summary,finalists=finalists,test={name:{b:aggregate([r for r in test_records if r['variant']==name and r['budget']==b])
        for b in ('top8','edge1000')} for name in finalists}))
    from report_capsule_generation_ablation import report
    report(args.output, ROOT/'docs')


if __name__ == '__main__': main()
