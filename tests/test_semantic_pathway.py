"""Regressions for the semantic pathway and the capsule/path-search fixes."""

from __future__ import annotations

from src.adapters.embedding.adapter import EmbeddingAdapter, EmbeddingResult
from src.adapters.storage.graph_store import GraphEdge, GraphNode
from src.optimized_grag.graph import LocalGraph
from src.optimized_grag.models import FeatureStructuralEncoder
from src.optimized_grag.partitioning.supergraph import (
    CapsuleSupergraph,
    build_capsule_supergraph,
)
from src.optimized_grag.partitioning.types import GraphCapsule
from src.optimized_grag.retrieval import BoundedLocalPathSearcher, CapsuleIndex


class TopicEmbedding(EmbeddingAdapter):
    """Two-dimensional toy space: axis 0 = 'semantic topic', axis 1 = anything else."""

    model_name = "toy"

    def embed_texts(self, texts):
        return EmbeddingResult(
            vectors=[
                [1.0, 0.0] if "semantic topic" in text.lower() else [0.0, 1.0]
                for text in texts
            ],
            model="toy",
        )


def _capsule(capsule_id: str, *node_names: str, edges=()) -> GraphCapsule:
    nodes = [
        GraphNode(id=name.lower().replace(" ", "_"), properties={"name": name})
        for name in node_names
    ]
    return GraphCapsule(
        id=capsule_id,
        anchor_id=nodes[0].id,
        region_id="region:0",
        node_ids={node.id for node in nodes},
        edge_ids={edge.id for edge in edges},
        nodes=nodes,
        edges=list(edges),
    )


def test_semantic_similarity_beats_unreserved_seed_capsules() -> None:
    # Four noisy seeds, only one gets a reserved capsule; the semantically
    # matching capsule must outrank the remaining seed-only capsules.
    seeds = ["in", "according", "after", "between"]
    capsules = [_capsule(f"capsule:{seed}", seed.title()) for seed in seeds]
    capsules.append(_capsule("capsule:semantic", "Semantic Topic"))
    index = CapsuleIndex(
        structural_encoder=FeatureStructuralEncoder(), max_reserved_seed_capsules=1
    )
    index.build(
        capsules=capsules,
        embedding_adapter=TopicEmbedding(),
        supergraph=CapsuleSupergraph(),
    )

    selected = index.candidates(
        query="question about a topic",
        query_vector=[1.0, 0.0],
        query_entities=[],
        seed_node_ids=seeds,
        limit=2,
    )

    assert selected[0].metadata["matched_seed_ids"]  # one reserved seed capsule
    assert selected[1].capsule.id == "capsule:semantic"
    assert selected[1].text_score == 1.0


def test_exact_seed_route_orders_seed_capsules_by_semantic_similarity() -> None:
    # Previously the smallest capsule containing the seed always won.
    small_irrelevant = _capsule("capsule:a_small", "Seed", "Noise")
    large_relevant = _capsule(
        "capsule:b_large", "Seed", "Semantic Topic", "Other", "More"
    )
    index = CapsuleIndex(structural_encoder=FeatureStructuralEncoder())
    index.build(
        capsules=[small_irrelevant, large_relevant],
        embedding_adapter=TopicEmbedding(),
        supergraph=CapsuleSupergraph(),
    )

    without_query = index.exact_seed_candidates(seed_node_ids=["seed"], limit=1)
    with_query = index.exact_seed_candidates(
        seed_node_ids=["seed"], limit=1, query_vector=[1.0, 0.0]
    )

    assert without_query[0].capsule.id == "capsule:a_small"
    assert with_query[0].capsule.id == "capsule:b_large"
    assert with_query[0].metadata["semantic_available"] is True


def test_capsule_summary_is_readable_and_connectivity_ordered() -> None:
    edges = [
        GraphEdge(id="e1", source_id="film", target_id="director", type="DIRECTED_BY"),
        GraphEdge(id="e2", source_id="film", target_id="actor", type="STARRED_ACTORS"),
        GraphEdge(id="e3", source_id="actor", target_id="director", type="RELATED"),
    ]
    capsule = GraphCapsule(
        id="capsule:region:9:film",
        anchor_id="film",
        region_id="region:9",
        node_ids={"film", "director", "actor", "aardvark"},
        edge_ids={edge.id for edge in edges},
        nodes=[
            GraphNode(id="aardvark", properties={"name": "Aardvark"}),
            GraphNode(id="actor", properties={"name": "Some Actor"}),
            GraphNode(id="director", properties={"name": "Some Director"}),
            GraphNode(id="film", properties={"name": "The Film"}),
        ],
        edges=edges,
    )

    summary = capsule.summary
    assert summary.startswith("About The Film.")
    assert "capsule:region" not in summary
    assert "directed by" in summary and "starred actors" in summary
    # Connected entities precede the isolated, alphabetically-first node.
    assert summary.index("Some Actor") < summary.index("Aardvark")


def test_plan_paths_keep_every_endpoint_for_symbolic_answers() -> None:
    nodes = [GraphNode(id="seed"), *(GraphNode(id=f"t{i}") for i in range(5))]
    edges = [
        GraphEdge(id=f"e{i}", source_id="seed", target_id=f"t{i}", type="R")
        for i in range(5)
    ]
    graph = LocalGraph.from_nodes_edges(nodes, edges)
    searcher = BoundedLocalPathSearcher(final_paths=2)
    searcher.prepare_graph(graph)

    every = searcher.plan_paths(graph, ["seed"], [("R", "out")])
    rendered = searcher.search_plan(graph, ["seed"], [("R", "out")])

    assert {path.nodes[-1].id for path in every} == {f"t{i}" for i in range(5)}
    assert len(rendered) == 2


def test_relation_semantics_reorder_neighbors_without_lexical_match() -> None:
    nodes = [GraphNode(id=node_id) for node_id in ("movie", "a_year", "z_actor")]
    edges = [
        GraphEdge(id="y", source_id="movie", target_id="a_year", type="RELEASE_YEAR"),
        GraphEdge(id="s", source_id="movie", target_id="z_actor", type="STARRED_ACTORS"),
    ]
    graph = LocalGraph.from_nodes_edges(nodes, edges)
    searcher = BoundedLocalPathSearcher()
    terms = {"who", "acted", "in", "movie"}

    lexical = searcher._ranked_neighbors(graph, "movie", terms, terms, relation_only=True)
    semantic = searcher._ranked_neighbors(
        graph,
        "movie",
        terms,
        terms,
        relation_only=True,
        relation_semantic={"STARRED_ACTORS": 1.0, "RELEASE_YEAR": 0.0},
    )

    assert [item[0] for item in lexical] == ["a_year", "z_actor"]
    assert [item[0] for item in semantic] == ["z_actor", "a_year"]


def test_ranked_neighbor_cache_is_keyed_by_graph() -> None:
    full = LocalGraph.from_nodes_edges(
        [GraphNode(id="a"), GraphNode(id="b"), GraphNode(id="c")],
        [
            GraphEdge(id="ab", source_id="a", target_id="b", type="R"),
            GraphEdge(id="ac", source_id="a", target_id="c", type="R"),
        ],
    )
    merged = LocalGraph.from_nodes_edges(
        [GraphNode(id="a"), GraphNode(id="b")],
        [GraphEdge(id="ab", source_id="a", target_id="b", type="R")],
    )
    searcher = BoundedLocalPathSearcher()
    cache: dict = {}

    searcher._ranked_neighbors(full, "a", set(), set(), ranked_neighbors_cache=cache)
    from_merged = searcher._ranked_neighbors(
        merged, "a", set(), set(), ranked_neighbors_cache=cache
    )

    # A shared cache used to hand the full-graph neighbour "c" to the merged
    # graph, which then raised KeyError on graph.nodes["c"].
    assert [neighbor for neighbor, _ in from_merged] == ["b"]


def test_supergraph_links_every_overlapping_capsule_pair() -> None:
    nodes = [GraphNode(id=node_id) for node_id in ("x", "shared", "y", "z")]
    edges = [
        GraphEdge(id="x-s", source_id="x", target_id="shared", type="R"),
        GraphEdge(id="s-y", source_id="shared", target_id="y", type="R"),
        GraphEdge(id="s-z", source_id="shared", target_id="z", type="R"),
    ]
    graph = LocalGraph.from_nodes_edges(nodes, edges)
    first = _capsule_from(graph, "capsule:1", ["x", "shared"], ["x-s"])
    second = _capsule_from(graph, "capsule:2", ["shared", "y"], ["s-y"])
    third = _capsule_from(graph, "capsule:3", ["shared", "z"], ["s-z"])

    supergraph = build_capsule_supergraph([first, second, third], graph=graph)

    # The old single-owner rule gave the shared node to capsule:1 only, so
    # capsule:2 and capsule:3 were never linked to each other.
    assert supergraph.neighbors("capsule:2").get("capsule:3") == 1.0
    assert supergraph.neighbors("capsule:1").get("capsule:2") == 1.0


def _capsule_from(graph, capsule_id, node_ids, edge_ids) -> GraphCapsule:
    return GraphCapsule(
        id=capsule_id,
        anchor_id=node_ids[0],
        region_id="region:0",
        node_ids=set(node_ids),
        edge_ids=set(edge_ids),
        nodes=[graph.nodes[node_id] for node_id in node_ids],
        edges=[graph.edges[edge_id] for edge_id in edge_ids],
    )


def test_rgcn_without_projector_keeps_semantic_routing_and_rejects_stale_build(tmp_path) -> None:
    import json
    import numpy as np
    from src.optimized_grag.models import TrainedStructuralEncoder, capsule_fingerprint

    capsule = _capsule("capsule:semantic", "Semantic Topic")
    np.savez_compressed(
        tmp_path / "vectors.npz",
        capsule_ids=np.asarray([capsule.id]),
        embeddings=np.asarray([[1.0, 0.0]], dtype="float32"),
    )
    (tmp_path / "capsule_rgcn_metadata.json").write_text(
        json.dumps(
            {
                "projection_manifest": "vectors.npz",
                "capsule_fingerprint": capsule_fingerprint([capsule]),
            }
        ),
        encoding="utf-8",
    )
    encoder = TrainedStructuralEncoder(tmp_path)
    assert encoder.bind_capsules([capsule]) == 1.0
    assert encoder.structural_vectors_enabled
    assert not encoder.trained_space_enabled

    index = CapsuleIndex(structural_encoder=encoder)
    index.build(
        capsules=[capsule],
        embedding_adapter=TopicEmbedding(),
        supergraph=CapsuleSupergraph(),
    )
    assert index.retrieval_mode == "semantic_text"
    assert index.structural_space_enabled
    selected = index.exact_seed_candidates(
        seed_node_ids=["semantic_topic"], query_vector=[1.0, 0.0], limit=1,
    )
    assert selected[0].metadata["semantic_available"]
    assert selected[0].metadata["structural_available"]

    # Same ID, different membership must disable all exported vectors on rebind.
    changed = _capsule(capsule.id, "Semantic Topic", "New Node")
    assert encoder.bind_capsules([changed]) == 1.0
    assert not encoder.structural_vectors_enabled
    index.build(
        capsules=[changed],
        embedding_adapter=TopicEmbedding(),
        supergraph=CapsuleSupergraph(),
    )
    assert not index.structural_space_enabled
    assert index.structural_similarity([capsule.id], [capsule.id]) is None
