"""Bounded UI payloads built from real retrieval records, without gold labels."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any


def expand_capsule_graph(evidence_graph: dict, context) -> dict:
    """Add real neighboring facts from selected capsules for a network view.

    Context-only evidence remains identifiable. Neighbor nodes are visual context,
    never appended to the LLM prompt or counted as rendered evidence.
    """
    nodes = {node["id"]: {**node, "evidence": True} for node in evidence_graph["nodes"]}
    edges = {edge["id"]: {**edge, "evidence": True} for edge in evidence_graph["edges"]}
    candidates = getattr(context, "selected_capsules", [])[:4]
    adjacency = defaultdict(list)
    all_nodes = {}
    for candidate in candidates:
        for node in candidate.capsule.nodes:
            all_nodes[node.id] = node
        for edge in candidate.capsule.edges:
            adjacency[edge.source_id].append(edge)
            adjacency[edge.target_id].append(edge)
    frontier = list(nodes)
    for node_id in frontier:
        for edge in adjacency[node_id]:
            if len(nodes) >= 85 or len(edges) >= 145:
                break
            other = edge.target_id if edge.source_id == node_id else edge.source_id
            if other not in nodes:
                node = all_nodes.get(other)
                if not node:
                    continue
                nodes[other] = {"id": other, "label": str(node.properties.get("name") or other), "kind": "neighbor", "depth": 1, "evidence": False}
                frontier.append(other)
            edges.setdefault(edge.id, {"id": edge.id, "source": edge.source_id, "target": edge.target_id,
                                       "relation": edge.type.lower().replace("_", " "), "score": 0, "evidence": False})
    return {"nodes": list(nodes.values()), "edges": list(edges.values()), "total_edges": len(edges), "truncated": False,
            "expanded": len(nodes) > len(evidence_graph["nodes"]), "evidence_edges": len(evidence_graph["edges"])}


def answer_list(text: str) -> list[str] | None:
    try:
        value = json.loads(text)
        if isinstance(value, dict) and isinstance(value.get("answers"), list):
            return [str(item) for item in value["answers"]]
    except (ValueError, TypeError):
        pass
    return None


def present_record(record: dict[str, Any], *, planner=None, saved: bool = True) -> dict:
    details = record.get("details", {})
    names: dict[str, str] = {}
    edges: dict[tuple, dict] = {}
    for unit in record.get("evidence_units", []):
        meta = unit.get("metadata", {})
        triple = meta.get("triple")
        if not triple or len(triple) != 3:
            continue
        source, relation, target = map(str, triple)
        match = re.search(r"^(.*?) -\[[^\]]+\]-> (.*)$", unit.get("text", ""))
        names.setdefault(source, str(meta.get("subject") or (match[1] if match else source.replace("_", " "))))
        names.setdefault(target, str(meta.get("object") or (match[2] if match else target.replace("_", " "))))
        edges.setdefault((source, relation, target), {
            "id": unit["id"], "source": source, "target": target,
            "relation": relation.lower().replace("_", " "),
            "relation_type": relation.upper(), "score": unit.get("score", 0),
        })
    seeds = record.get("seed_node_ids", [])
    answer_text = record.get("generated_answer", "")
    answers = answer_list(answer_text) if answer_text else None
    origin = ("Saved symbolic answer" if details.get("answer_mode") == "learned_plan_symbolic_execution" else "Saved model answer") if saved else "Live pipeline answer"
    # Retrieval-only reports contain no generated answers. A learned directed
    # plan may be executed on ONLY their retrieved facts for an honest demo.
    # This replay reconstruction is outside the original recorded latency.
    answer_ids: set[str] = set()
    if answers is None and planner and record["system"] == "optimized_grag":
        plans = planner.predict(record["question"], 1)
        if plans and plans[0][1] >= 0.55:
            frontier = set(seeds)
            for relation, direction in plans[0][0]:
                next_ids = set()
                for edge in edges.values():
                    if edge["relation_type"] != relation.upper():
                        continue
                    start, end = (edge["source"], edge["target"]) if direction == "out" else (edge["target"], edge["source"])
                    if start in frontier:
                        next_ids.add(end)
                frontier = next_ids
            answer_ids = frontier - set(seeds)
            answers = sorted({names.get(node, node) for node in answer_ids})
            origin = "Reconstructed from saved retrieved facts"
    if answers is not None:
        if answers:
            markdown = "\n".join(f"- **{item}**" for item in answers)
        else:
            markdown = "No supported answer was found in the retrieved evidence."
        answer_ids.update(node for node, name in names.items() if name.casefold() in {a.casefold() for a in answers})
    elif answer_text:
        markdown = answer_text
    else:
        origin = "Retrieval only"
        markdown = "This run recorded **retrieval only**. Answer generation was not measured. Explore the ranked evidence below, or enable generation for a live comparison."

    # Prefer a connected display around the question entity, capped for legibility.
    adjacent: dict[str, list[dict]] = defaultdict(list)
    for edge in edges.values():
        adjacent[edge["source"]].append(edge)
        adjacent[edge["target"]].append(edge)
    selected_edges: dict[str, dict] = {}
    distances = {seed: 0 for seed in seeds if seed in names}
    frontier = list(distances)
    for node in frontier:
        for edge in adjacent[node]:
            if len(selected_edges) >= 28:
                break
            other = edge["target"] if edge["source"] == node else edge["source"]
            if other not in distances:
                if len(distances) >= 22:
                    continue
                distances[other] = distances[node] + 1
                frontier.append(other)
            selected_edges[edge["id"]] = edge
    if not selected_edges:
        for edge in list(edges.values())[:18]:
            selected_edges[edge["id"]] = edge
            distances.setdefault(edge["source"], 1)
            distances.setdefault(edge["target"], 2)
    nodes = [{"id": node, "label": names[node], "kind": "seed" if node in seeds else "answer" if node in answer_ids else "entity", "depth": depth}
             for node, depth in distances.items() if node in names]
    stage_ms: dict[str, float] = defaultdict(float)
    for name, value in details.get("stage_ms", {}).items():
        stage_ms[name.split(".")[-1]] += float(value)
    return {
        "system": record["system"], "answer": markdown,
        "answers": answers or [], "answer_origin": origin,
        "latency_ms": record.get("latency_seconds", 0) * 1000,
        "cpu_ms": details.get("cpu_ms"),
        "context_chars": len(record.get("context_text", "")),
        "evidence_count": len(record.get("evidence_units", [])),
        "capsule_count": len(record.get("capsule_ids", [])),
        "embedding_calls": 0 if details.get("query_embedding_skipped") else (1 if record["system"] == "normal_grag" else None),
        "llm_calls": details.get("llm_calls", 0 if not answer_text else None),
        "stage_ms": dict(stage_ms), "graph": {
            "nodes": nodes, "edges": list(selected_edges.values()),
            "total_edges": len(edges), "truncated": len(selected_edges) < len(edges),
        },
        "evidence": [{"id": unit["id"], "text": unit["text"], "score": unit.get("score", 0)} for unit in record.get("evidence_units", [])[:40]],
        "context": record.get("context_text", ""),
        "details": {key: details[key] for key in ["path_search_mode", "relation_plan_confidence", "retrieval_scope", "expanded_graph_nodes", "expanded_graph_edges", "graph_nodes", "graph_edges"] if key in details},
    }
