"""Offline diversified capsule postings and bounded immutable boundary views."""
from collections import defaultdict
from dataclasses import dataclass, replace
import hashlib
import json

from .capsule_paths import build_metadata, retrieve, validate_plan


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def postings_hash(postings):
    return canonical_hash([[list(key), list(ids)] for key, ids in sorted(postings.items())])


def diverse_postings(metadata):
    containing = defaultdict(list)
    for cid, directed in sorted(metadata.buckets.items()):
        for (rel, direction), nodes in directed.items():
            for node in nodes:
                containing[node, rel, direction].append(cid)
    postings = {}
    for (node, rel, direction), candidates in sorted(containing.items()):
        seen, chosen = set(), []
        for _ in range(4):
            best = None
            for cid in candidates:
                if cid in chosen:
                    continue
                edges = {eid for eid, _ in metadata.buckets[cid][rel, direction][node]}
                rank = (-len(edges - seen), -len(edges), cid)
                if best is None or rank < best[0]:
                    best = rank, cid, edges
            if best is None or best[0][0] == 0:
                break
            chosen.append(best[1])
            seen.update(best[2])
        postings[node, rel, direction] = tuple(chosen)
    return postings


@dataclass(frozen=True)
class PayloadView:
    id: str
    node_ids: frozenset
    edge_ids: frozenset
    edges: tuple
    boundary_node_ids: frozenset


def base_inventory(capsules):
    digest = hashlib.sha256()
    for c in sorted(capsules, key=lambda c: c.id):
        digest.update(json.dumps([c.id, sorted(c.node_ids), sorted(c.edge_ids),
                       sorted(c.boundary_node_ids)], separators=(',', ':')).encode())
        digest.update(b'\n')
    return digest.hexdigest()


def build_boundary_extensions(base_capsules, graph_edges, costs, *, expected_missing=3963):
    """Offline constructor: no questions, predictions, or query-specific state."""
    hosts = {c.id: c for c in base_capsules}
    node_hosts, matching, total, represented = defaultdict(list), defaultdict(int), defaultdict(int), set()
    for cap in sorted(base_capsules, key=lambda c: c.id):
        if len(cap.node_ids) > 900 or len(cap.edge_ids) > 3200 or len(cap.boundary_node_ids) > 270:
            raise ValueError('Base host exceeds construction limits')
        for node in cap.node_ids:
            node_hosts[node].append(cap.id)
        for edge in cap.edges:
            reference = graph_edges[edge.id]
            if ((edge.source_id, edge.type, edge.target_id) !=
                    (reference.source_id, reference.type, reference.target_id)):
                raise ValueError('Conflicting base signature')
            represented.add(edge.id)
            matching[cap.id, edge.source_id, edge.type, 'out'] += 1
            matching[cap.id, edge.target_id, edge.type, 'in'] += 1
            for node in {edge.source_id, edge.target_id}:
                total[cap.id, node] += 1
    missing = sorted(set(graph_edges) - represented)
    if expected_missing is not None and len(missing) != expected_missing:
        raise ValueError('Missing-edge inventory mismatch')
    groups = defaultdict(list)
    for eid in missing:
        edge = graph_edges[eid]
        if eid not in costs or not isinstance(costs[eid], int) or costs[eid] < 0 or edge.type != edge.type.upper():
            raise ValueError('Missing-edge cost/signature mismatch')
        groups[edge.source_id, edge.type, 'out'].append(eid)
        groups[edge.target_id, edge.type, 'in'].append(eid)
    added_edges, added_nodes = defaultdict(set), defaultdict(set)
    placements, unplaced = [], []
    for key, eids in sorted(groups.items(), key=lambda pair: (-len(pair[1]), *pair[0])):
        node, rel, direction = key
        ranked = sorted(node_hosts[node], key=lambda cid: (
            -matching[cid, node, rel, direction], -total[cid, node], len(hosts[cid].edge_ids), cid))
        chosen = None
        for cid in ranked:
            cap = hosts[cid]
            proposed_edges = added_edges[cid] | set(eids)
            proposed_nodes = added_nodes[cid] | {
                n for eid in eids for n in (graph_edges[eid].source_id, graph_edges[eid].target_id)
                if n not in cap.node_ids}
            if (len(proposed_edges) <= 64 and len(proposed_nodes) <= 64
                    and len(cap.edge_ids) + len(proposed_edges) <= 3200
                    and len(cap.node_ids) + len(proposed_nodes) <= 900
                    and len(cap.boundary_node_ids | proposed_nodes) <= 334):
                chosen = cid
                added_edges[cid], added_nodes[cid] = proposed_edges, proposed_nodes
                break
        record = dict(key=list(key), edges=sorted(eids), host=chosen)
        (placements if chosen is not None else unplaced).append(record)
    host_manifest = {cid: dict(edges=sorted(edges), nodes=sorted(added_nodes[cid]))
                     for cid, edges in sorted(added_edges.items()) if edges}
    manifest = dict(schema='astra-round2-boundary-v1', base_inventory_sha256=base_inventory(base_capsules),
                    constraints=dict(nodes=900, edges=3200, boundary=334, base_boundary=270,
                                     added_edges=64, new_nodes=64, added_memberships=7926,
                                     radius='base radius five plus at most one edge; base-node hosts only'),
                    hosts=host_manifest, placements=placements, unplaced=unplaced,
                    missing_count=len(missing), added_memberships=sum(len(x['edges']) for x in host_manifest.values()))
    assert manifest['added_memberships'] <= 2 * len(missing) <= 7926
    views = assemble_views(base_capsules, graph_edges, manifest)
    covered = represented | set().union(*(set(x['edges']) for x in host_manifest.values())) if host_manifest else represented
    manifest['coverage'] = dict(base=len(represented), derived=len(covered), missing_after=len(graph_edges) - len(covered))
    manifest['derived_inventory_sha256'] = base_inventory(views)
    manifest['size_distributions']={field:dict(min=min(values),max=max(values),total=sum(values))
        for field,values in {
            'nodes':[len(c.node_ids) for c in views], 'edges':[len(c.edge_ids) for c in views],
            'boundaries':[len(c.boundary_node_ids) for c in views]}.items()}
    manifest['manifest_version'] = canonical_hash(manifest)
    return views, manifest


def assemble_views(base_capsules, graph_edges, manifest):
    views = []
    for cap in sorted(base_capsules, key=lambda c: c.id):
        entry = manifest['hosts'].get(cap.id, dict(edges=[], nodes=[]))
        views.append(PayloadView(cap.id, frozenset(cap.node_ids | set(entry['nodes'])),
            frozenset(cap.edge_ids | set(entry['edges'])),
            tuple(sorted((*cap.edges, *(graph_edges[eid] for eid in entry['edges'])), key=lambda e: e.id)),
            frozenset(cap.boundary_node_ids | set(entry['nodes']))))
    return tuple(views)


def metadata_view(base, *, postings):
    return replace(base, postings=postings)


def retrieve_round2(index, seed, plan, base, mode_metadata, costs, header, budget, mode, packer):
    if mode not in ('B', 'D', 'H'):
        raise ValueError('Invalid round-two method')
    normalized = validate_plan(plan)
    # Null/one-step evidence and predictions must match the incumbent exactly.
    metadata = base if mode == 'B' or normalized is None or len(normalized) == 1 else mode_metadata
    delivery = retrieve(index, seed, plan, metadata, costs, header, budget, 'B', packer)
    # v2's fallback uses the original candidates. Its accounting uses the active
    # metadata's payload sizes, so attempted augmented memberships stay charged.
    return delivery, metadata
