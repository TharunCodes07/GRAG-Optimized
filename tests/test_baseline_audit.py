"""Baseline correctness checks needed for a fair GraphRAG comparison."""
from src.adapters.storage.graph_store import GraphEdge, GraphNode, InMemoryGraphStore, GraphNeighborhood
from src.adapters.storage.vector_store import VectorDocument, VectorSearchResult
from src.g_rag.context import ContextBuilder
from src.g_rag.ranking import ProductionEvidenceRanker


def test_node_budget_preserves_facts_between_retained_seed_nodes():
    store = InMemoryGraphStore()
    store.upsert_nodes([GraphNode(id=n) for n in ("a", "b", "c")])
    store.upsert_edges([
        GraphEdge(id="ab", source_id="a", target_id="b", type="LINK"),
        GraphEdge(id="ac", source_id="a", target_id="c", type="LINK"),
    ])
    result = store.get_neighbors(["a", "b"], depth=2, limit=2)
    assert {n.id for n in result.nodes} == {"a", "b"}
    assert {e.id for e in result.edges} == {"ab"}


def test_context_uses_node_ids_when_display_names_are_missing():
    text = ContextBuilder().build(vector_results=[], graph_neighborhood=GraphNeighborhood(
        seed_ids=("a",), nodes=[GraphNode(id="a"), GraphNode(id="b")],
        edges=[GraphEdge(id="ab", source_id="a", target_id="b", type="LINK")],
    ))
    assert "a -[LINK]-> b" in text
    assert "None" not in text


def test_stopword_only_entity_name_does_not_receive_exact_match_bonus():
    results = [VectorSearchResult(document=VectorDocument(
        id=key, vector=[1.0], text="unrelated evidence", metadata=metadata,
    ), score=0.5) for key, metadata in [("a", {"subject": "The"}), ("b", {})]]
    ranked = ProductionEvidenceRanker().rank_vectors(
        query="Who directed Alpha?", results=results, limit=2,
    )
    assert ranked[0].score == ranked[1].score
