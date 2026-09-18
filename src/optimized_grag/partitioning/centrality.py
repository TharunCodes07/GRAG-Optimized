"""Deterministic sampled shortest-path betweenness, computed only offline."""

from collections import deque
import random
from src.optimized_grag.graph import LocalGraph


def sampled_betweenness(
    graph: LocalGraph, samples: int = 16, seed: int = 42
) -> dict[str, float]:
    nodes = sorted(graph.nodes)
    if samples <= 0 or not nodes:
        return dict.fromkeys(nodes, 0.0)
    adjacency = {n: sorted({v for v, _ in graph.neighbors(n) if v != n}) for n in nodes}
    scores = dict.fromkeys(nodes, 0.0)
    sources = random.Random(seed).sample(nodes, min(samples, len(nodes)))
    for source in sources:
        stack, queue = [], deque([source])
        predecessors = {source: []}
        distance, paths = {source: 0}, {source: 1.0}
        while queue:
            node = queue.popleft()
            stack.append(node)
            for neighbor in adjacency[node]:
                if neighbor not in distance:
                    distance[neighbor] = distance[node] + 1
                    paths[neighbor] = 0.0
                    predecessors[neighbor] = []
                    queue.append(neighbor)
                if distance[neighbor] == distance[node] + 1:
                    paths[neighbor] += paths[node]
                    predecessors[neighbor].append(node)
        dependency = dict.fromkeys(stack, 0.0)
        for node in reversed(stack):
            for previous in predecessors[node]:
                dependency[previous] += (
                    paths[previous] / paths[node] * (1.0 + dependency[node])
                )
            if node != source:
                scores[node] += dependency[node]
    scale = max(scores.values(), default=0.0) or 1.0
    return {n: v / scale for n, v in scores.items()}
