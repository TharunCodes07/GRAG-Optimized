"""Bounded, predicted-plan partial-capsule delivery. No KB adjacency is accepted.

The offline equivalent of inspecting each opened capsule is a capsule-scoped
directed bucket map. Postings contain capsule IDs only, never neighbor unions.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class Limits:
    steps: int = 3
    frontier: int = 128
    witnesses: int = 2
    inspections: int = 40000
    initial: int = 32
    extra: int = 32
    memberships: int = 204800
    posting_step2: int = 512
    posting_step3: int = 128


LIMITS = Limits()


def validate_plan(plan):
    if plan is None:
        return None
    if not isinstance(plan, (tuple, list)) or not 1 <= len(plan) <= 3:
        raise ValueError('Unexpected predicted plan length')
    normalized = []
    for step in plan:
        if (not isinstance(step, (list, tuple)) or len(step) != 2
                or not isinstance(step[0], str) or not step[0]
                or step[1] not in ('in', 'out')):
            raise ValueError('Malformed predicted relation/direction')
        normalized.append((step[0].upper(), step[1]))
    return tuple(normalized)


@dataclass
class CapsuleMetadata:
    capsules: dict
    buckets: dict
    postings: dict
    signatures: dict
    seed_memberships: dict
    build_audit: dict


def build_metadata(capsules, costs, *, graph_edges=None):
    """Build once from capsule edges only; graph_edges validates, never routes."""
    by_id, buckets, ranks, signatures = {}, {}, defaultdict(list), {}
    seed_memberships = defaultdict(int)
    memberships = 0
    # Share immutable directed edge pairs between capsule-scoped maps.
    pairs = {}
    for capsule in sorted(capsules, key=lambda c: c.id):
        if capsule.id in by_id:
            raise ValueError('Duplicate capsule ID')
        by_id[capsule.id] = capsule
        if len(capsule.edges) != len(capsule.edge_ids):
            raise ValueError('Duplicate or mismatched capsule edge IDs')
        if {e.id for e in capsule.edges} != capsule.edge_ids:
            raise ValueError('Capsule edge IDs disagree with payload')
        local = defaultdict(lambda: defaultdict(list))
        counts = defaultdict(int)
        for node in capsule.node_ids:
            seed_memberships[node] += 1
        for edge in sorted(capsule.edges, key=lambda e: e.id):
            sig = (edge.source_id, edge.type, edge.target_id)
            if (edge.type != edge.type.upper() or edge.id not in costs
                    or not isinstance(costs[edge.id], int) or costs[edge.id] < 0
                    or edge.source_id not in capsule.node_ids
                    or edge.target_id not in capsule.node_ids):
                raise ValueError('Capsule direction, endpoint or cost mismatch')
            if edge.id in signatures and signatures[edge.id] != sig:
                raise ValueError('Inconsistent edge ID')
            signatures[edge.id] = sig
            if graph_edges is not None:
                ref = graph_edges[edge.id]
                if (ref.source_id, ref.type, ref.target_id) != sig:
                    raise ValueError('Capsule/KB edge mismatch')
            for node, direction, target in ((edge.source_id, 'out', edge.target_id),
                                             (edge.target_id, 'in', edge.source_id)):
                pair = pairs.setdefault((edge.id, direction), (edge.id, target))
                local[(edge.type, direction)][node].append(pair)
                counts[(node, edge.type, direction)] += 1
        buckets[capsule.id] = {rd: {node: tuple(es) for node, es in nodes.items()}
                               for rd, nodes in local.items()}
        for key, count in counts.items():
            ranks[key].append((-count, capsule.id))
        memberships += len(capsule.edge_ids)
    postings = {key: tuple(cid for _, cid in sorted(values)[:4])
                for key, values in ranks.items()}
    return CapsuleMetadata(by_id, buckets, postings, signatures,
                           dict(seed_memberships), dict(
        capsules=len(by_id), memberships=memberships,
        max_capsule_edges=max((len(c.edge_ids) for c in capsules), default=0),
        represented_facts=len(signatures), posting_keys=len(postings),
        posting_entries=sum(map(len, postings.values())),
        max_seed_memberships=max(seed_memberships.values(), default=0),
        preparation='Capsule-scoped directed buckets; postings retain at most four IDs/key'))


@dataclass
class Delivery:
    allowed: set
    tokens: int
    sources: dict
    admitted: list
    pool: list
    counters: dict
    witnesses: dict = field(default_factory=dict)


class HardTrip(Exception):
    pass


def pack_paths(terminal, costs, header, budget):
    """First one complete witness/endpoint, then second; skip without prefixes."""
    paths = {node: sorted(ws, key=lambda w: (sum(costs[e] for e in set(w)), w))
             for node, ws in terminal.items()}
    allowed, used = set(), header
    for rank in range(2):
        ordered = sorted((sum(costs[e] for e in set(ws[rank])), node, ws[rank])
                         for node, ws in paths.items() if len(ws) > rank)
        for _, _node, witness in ordered:
            missing = set(witness) - allowed
            extra = sum(costs[e] for e in missing)
            if used + extra <= budget:
                allowed.update(missing)
                used += extra
    assert used == header + sum(costs[e] for e in allowed) <= budget
    return allowed, used


def retrieve(index, seed, plan, metadata, costs, header, budget, mode,
             packer: Callable, *, limits=LIMITS):
    """Routing inputs intentionally exclude question, ID, hop and annotations."""
    plan = validate_plan(plan)
    if mode not in ('C', 'P', 'B') or header > budget:
        raise ValueError('Invalid mode or token ceiling')
    pool = index.exact_seed_candidates(seed_node_ids=[seed], limit=32, query_vector=[])
    counters = dict(seed_memberships=metadata.seed_memberships.get(seed, 0),
                    opened_memberships=0, extra_capsules=0,
                    inspected_pairs=0, posting_requests_step2=0,
                    posting_requests_step3=0, widths=[1], hard_trip=None,
                    fallback=None, extra_saturated=False)
    initial = [c.capsule.id for c in pool]
    admitted, source, directed = [], {}, defaultdict(lambda: defaultdict(dict))

    def control(reason):
        counters['fallback'] = reason
        allowed, tokens = packer(pool, costs, budget, header)
        opened = list(dict.fromkeys(initial + admitted))
        counters['opened_memberships'] = sum(len(metadata.capsules[cid].edge_ids) for cid in opened)
        # Only delivered edges need provenance on C; all attempts remain charged.
        provenance = {}
        for candidate in pool:
            cid = candidate.capsule.id
            for eid in candidate.capsule.edge_ids & allowed:
                provenance.setdefault(eid, cid)
        assert tokens == header + sum(costs[e] for e in allowed) <= budget
        return Delivery(allowed, tokens, provenance, opened,
                        pool, counters)

    if mode == 'C' or plan is None or len(plan) == 1:
        return control('current' if mode == 'C' else 'null_or_one_step')

    needed = set(plan)

    def admit(cid, extra=False):
        if cid in admitted:
            return
        if extra and counters['extra_capsules'] >= limits.extra:
            counters['extra_saturated'] = True
            return
        cap = metadata.capsules[cid]
        if len(admitted) >= limits.initial + limits.extra:
            raise HardTrip('capsules')
        if counters['opened_memberships'] + len(cap.edge_ids) > limits.memberships:
            raise HardTrip('memberships')
        counters['opened_memberships'] += len(cap.edge_ids)
        admitted.append(cid)
        if extra:
            counters['extra_capsules'] += 1
            if counters['extra_capsules'] == limits.extra:
                counters['extra_saturated'] = True
        for rd in sorted(needed):
            for node, edges in metadata.buckets[cid].get(rd, {}).items():
                target_bucket = directed[rd][node]
                for eid, target in edges:
                    target_bucket[eid] = target
                    source.setdefault(eid, cid)

    terminal = {}
    try:
        if len(initial) > limits.initial:
            raise HardTrip('initial_capsules')
        if len(plan) > limits.steps:
            raise HardTrip('steps')
        for cid in initial:
            admit(cid)
        frontier = {seed: [()]}
        for step, rd in enumerate(plan):
            if mode == 'B' and step:
                key = f'posting_requests_step{step + 1}'
                ceiling = limits.posting_step2 if step == 1 else limits.posting_step3
                for rank in range(4 if step == 1 else 1):
                    for node in sorted(frontier):
                        if counters[key] >= ceiling:
                            raise HardTrip('posting_requests')
                        counters[key] += 1
                        posting = metadata.postings.get((node, *rd), ())
                        if rank < len(posting):
                            admit(posting[rank], extra=True)
            after = {}
            for node, witnesses in sorted(frontier.items()):
                matching = sorted(directed[rd].get(node, {}).items())
                for used in witnesses:
                    for eid, target in matching:
                        if counters['inspected_pairs'] >= limits.inspections:
                            raise HardTrip('inspections')
                        counters['inspected_pairs'] += 1  # includes rejected repeats
                        if eid in used:
                            continue
                        if target not in after:
                            if len(after) >= limits.frontier:
                                raise HardTrip('frontier')
                            after[target] = []
                        bucket = after[target]
                        if len(bucket) < limits.witnesses and all(w[-1] != eid for w in bucket):
                            bucket.append((*used, eid))
            frontier = after
            counters['widths'].append(len(frontier))
            if not frontier:
                break
        if len(counters['widths']) == len(plan) + 1:
            terminal = {n: ws for n, ws in frontier.items() if n != seed}
        if not terminal:
            return control('no_complete_path')
        allowed, tokens = pack_paths(terminal, costs, header, budget)
        if not allowed:
            return control('no_fit')
    except HardTrip as error:
        counters['hard_trip'] = str(error)
        return control('hard_trip')
    return Delivery(allowed, tokens, {e: source[e] for e in allowed}, admitted,
                    pool, counters, terminal)


def audit_delivery(delivery, metadata, costs, header, budget):
    """Offline audit only: no returned entity or answer is used by routing."""
    assert delivery.tokens == header + sum(costs[e] for e in delivery.allowed) <= budget
    assert set(delivery.sources) == delivery.allowed
    admitted = set(delivery.admitted)
    for eid, cid in delivery.sources.items():
        assert cid in admitted and eid in metadata.capsules[cid].edge_ids
    candidates = set().union(*(metadata.capsules[c].edge_ids for c in admitted)) if admitted else set()
    nodes = set().union(*(metadata.capsules[c].node_ids for c in admitted)) if admitted else set()
    assert delivery.allowed <= candidates
    return dict(candidate_facts=len(candidates), expanded_entities=len(nodes),
                admitted_capsules=len(admitted), provenance_violations=0,
                budget_violations=0)
