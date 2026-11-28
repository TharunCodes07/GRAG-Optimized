"""Controls required for a dataset-independent framework evaluation."""
from src.helpers.evidence_format import source_evidence_block
from src.optimized_grag.config import OptimizedGraphRAGConfig
from src.optimized_grag.retrieval.context import OptimizedContextBuilder
from src.optimized_grag.retrieval.types import SourceSnippet


def test_source_header_preserves_title_and_publication():
    text = source_evidence_block("evidence", source="https://example.org/a/long/url", title="Article title")
    assert "Article title | example.org" in text
    assert text.endswith("\nevidence")


def test_generic_config_has_no_trained_dataset_planner():
    config = OptimizedGraphRAGConfig()
    assert config.relation_plan_artifact is None
    assert config.semantic_routing


def test_hybrid_source_ranking_does_not_treat_capsule_scores_as_cosines():
    from src.optimized_grag.partitioning.types import CapsuleCandidate, GraphCapsule
    from src.adapters.storage.graph_store import GraphNode
    capsule = GraphCapsule(id="c", anchor_id="n", region_id="r", node_ids={"n"}, edge_ids=set(),
        nodes=[GraphNode(id="n", properties={"text":"unrelated cooking material", "source_chunk_id":"noise", "source_document_id":"d"})], edges=[])
    builder = OptimizedContextBuilder(max_chars=2000,max_source_snippets=1,source_fusion_mode="hybrid_rerank")
    result = builder.build(query="quantum experiment", candidates=[CapsuleCandidate(capsule=capsule,score=1.0)],paths=[],
        extra_snippets=[SourceSnippet(id="relevant",text="quantum experiment results",score=0.9,capsule_id="dense",document_id="q")],
        dense_scorer=lambda ids:{key:(0.9 if key=="relevant" else 0.0) for key in ids})
    assert result.source_snippets[0].id=="relevant"


def test_disabling_capsule_semantics_keeps_dense_document_retrieval():
    from src.adapters.embedding import EmbeddingAdapter, EmbeddingResult
    from src.adapters.storage.graph_store import InMemoryGraphStore
    from src.adapters.storage.vector_store import InMemoryVectorStore
    from src.optimized_grag import OptimizedGraphRAG
    class Embedding(EmbeddingAdapter):
        def embed_texts(self, texts):
            return EmbeddingResult(vectors=[[1.0, 0.0] for _ in texts], model="fixture")
    pipeline = OptimizedGraphRAG(graph_store=InMemoryGraphStore(), vector_store=InMemoryVectorStore(),
        embedding_adapter=Embedding(), llm=None,
        config=OptimizedGraphRAGConfig(semantic_routing=False))
    pipeline.index_documents(["Aurora Observatory is located in Chile. Alpha meets Beta."])
    result = pipeline.retrieve("Where is Aurora Observatory?")
    assert result.details["semantic_routing"] is False
    assert result.details["query_embedding_skipped"] is False
    assert pipeline.capsule_index._retrieval_matrix is None
    assert result.source_snippets


def test_eighty_percent_retention_and_zero_baseline():
    from src.evaluation.framework_metrics import retention
    assert retention(0.4, 0.5) == 0.8
    assert retention(0.0, 0.0) is None
    assert retention(0.1, 0.0) is None


def test_source_publication_metadata_participates_in_shared_reranking():
    from src.adapters.storage.vector_store import VectorDocument, VectorSearchResult
    from src.g_rag.ranking import ProductionEvidenceRanker
    results = [VectorSearchResult(document=VectorDocument(
        id=name, vector=[1.0], text="The experiment reached a conclusion.",
        metadata={"url":url}),score=0.5) for name,url in [
            ("unrelated","https://other.org/article"),
            ("requested","https://sciencedaily.com/article")]]
    ranked = ProductionEvidenceRanker().rank_vectors(
        query="According to ScienceDaily what was concluded?",results=results,limit=1)
    assert ranked[0].document.id == "requested"
