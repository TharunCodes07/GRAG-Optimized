from types import SimpleNamespace
import pytest
from src.helpers import Document
from src.optimized_grag.graph_construction import (
    DocumentGraphConstructor,
    GraphConstructionConfig,
)
from src.optimized_grag.graph import LocalGraph, connected_components
from src.adapters.storage.graph_store import GraphNode, GraphEdge
from src.adapters.datasets.base import EvaluationSample
from src.adapters.datasets.sampling import stratified_sample, question_partition
from src.optimized_grag.partitioning import CapsuleConstructionPipeline
from src.optimized_grag.partitioning.centrality import sampled_betweenness
from src.optimized_grag.config import OptimizedGraphRAGConfig
from src.optimized_grag.retrieval.path_search import _path_text
from src.optimized_grag.retrieval.context import OptimizedContextBuilder
from src.optimized_grag.retrieval.types import EvidencePath
from src.evaluation.core import (
    RetrievalRecord,
    EvidenceUnit,
    evaluate_record,
    answer_set_scores,
    context_answer_recall,
)
from src.evaluation.runner import retrieval_record_from_output


def test_long_urls_preserve_every_full_chunk_and_distinct_chunk_edges():
    doc = Document(
        id="https://example.org/" + "a" * 130, text=("Alice met Bob in London. " * 160)
    )
    built = DocumentGraphConstructor(
        config=GraphConstructionConfig(chunk_size=850, chunk_overlap=100)
    ).from_documents([doc])
    chunks = [n for n in built.nodes if "Chunk" in n.labels]
    assert len(chunks) == len(built.chunks)
    assert {n.properties["text"] for n in chunks} == {c.text for c in built.chunks}
    assert any(len(n.properties["text"]) > 700 for n in chunks)
    assert all(
        e.source_id != e.target_id for e in built.edges if e.type == "NEXT_CHUNK"
    )


def test_capsules_are_valid_connected_and_portals_account_for_every_edge():
    nodes = [GraphNode(id=f"n{i}") for i in range(35)]
    edges = [
        GraphEdge(id=f"e{i}", source_id="n0", target_id=f"n{i}", type="ATTRIBUTE")
        for i in range(1, 35)
    ]
    graph = LocalGraph.from_nodes_edges(nodes, edges)
    result = CapsuleConstructionPipeline(
        config=OptimizedGraphRAGConfig(
            max_region_nodes=8,
            max_capsule_nodes=5,
            max_capsule_edges=4,
            anchors_per_region=1,
            max_capsules_per_region=1,
        )
    ).build(graph)
    covered = set()
    for capsule in result.capsules:
        assert len(capsule.nodes) <= 5 and len(capsule.edges) <= 4
        assert capsule.anchor_id in capsule.node_ids
        assert capsule.stats.node_count == len(capsule.nodes)
        assert all(
            e.source_id in capsule.node_ids and e.target_id in capsule.node_ids
            for e in capsule.edges
        )
        assert (
            len(
                connected_components(
                    LocalGraph.from_nodes_edges(capsule.nodes, capsule.edges)
                )
            )
            == 1
        )
        covered.update(capsule.edge_ids)
    assert covered | result.supergraph.portal_edge_ids == set(graph.edges)


def test_sampled_betweenness_identifies_bridge_and_is_deterministic():
    nodes = [GraphNode(id=str(i)) for i in range(7)]
    edges = [
        GraphEdge(id=str(i), source_id=str(i), target_id=str(i + 1), type="R")
        for i in range(6)
    ]
    graph = LocalGraph.from_nodes_edges(nodes, edges)
    scores = sampled_betweenness(graph, 7)
    assert max(scores, key=scores.get) == "3"
    assert scores == sampled_betweenness(graph, 7)


def test_sampling_precedes_truncation_and_preserves_ids():
    values = [(i, "a" if i < 80 else "b") for i in range(100)]
    selected = stratified_sample(values, 10, key=lambda v: v[1])
    assert len(selected) == 10 and sum(v[1] == "b" for v in selected) == 2
    assert selected == stratified_sample(values, 10, key=lambda v: v[1])
    assert question_partition("  What IS this? ") == question_partition("what is this?")


def test_answer_set_and_generation_attempt_denominators():
    assert context_answer_recall("American film", ["Eric"]) == 0
    assert context_answer_recall("Director Álvaro", ["Álvaro"]) == 1
    scores = answer_set_scores('{"answers":["Alice"]}', ["Alice", "Bob"])
    assert scores["recall"] == 0.5 and scores["f1"] == pytest.approx(2 / 3)
    assert answer_set_scores('["Alice","Bob"]', ["Alice", "Bob"])["exact_match"] == 1
    sample = EvaluationSample(
        id="q", question="?", answers=["Alice"], metadata={"answer_semantics": "set"}
    )
    empty = RetrievalRecord(
        system="x",
        sample_id="q",
        question="?",
        context_text="",
        details={"generation_attempted": True},
    )
    assert evaluate_record(sample, empty)["answer_set_f1"] == 0
    empty.details["generation_attempted"] = False
    assert evaluate_record(sample, empty)["answer_set_f1"] is None


def test_reversed_path_renders_true_direction_and_context_records_only_rendered_facts():
    film, person = (
        GraphNode(id="f", properties={"name": "Film"}),
        GraphNode(id="p", properties={"name": "Person"}),
    )
    edge = GraphEdge(id="e", source_id="f", target_id="p", type="DIRECTED_BY")
    assert _path_text([person, film], [edge]) == "Person <-[DIRECTED_BY]- Film"
    path = EvidencePath(
        nodes=[person, film],
        edges=[edge],
        text=_path_text([person, film], [edge]),
        score=1,
    )
    built = OptimizedContextBuilder(max_chars=5).build(
        query="?", candidates=[], paths=[path]
    )
    assert built.paths == []
    sample = EvaluationSample(
        id="q", question="?", answers=["Film"], metadata={"dataset": "MetaQA"}
    )
    output = SimpleNamespace(
        context_text=built.text,
        evidence_paths=built.paths,
        source_snippets=[],
        selected_capsules=[],
        seed_node_ids=[],
    )
    assert (
        retrieval_record_from_output(
            system="x", sample=sample, output=output, latency_seconds=0
        ).evidence_units
        == []
    )


def test_title_only_does_not_count_as_supporting_fact():
    sample = EvaluationSample(
        id="q",
        question="?",
        answers=["yes"],
        metadata={
            "evidence_list": [{"title": "Article", "fact": "The launch was on Monday"}]
        },
    )
    record = RetrievalRecord(
        system="x",
        sample_id="q",
        question="?",
        context_text="Article",
        evidence_units=[EvidenceUnit(id="Article", text="Article")],
    )
    assert evaluate_record(sample, record)["supporting_evidence_recall"] == 0


def test_duplicate_triples_never_cross_training_validation():
    from src.optimized_grag.models.rgcn import split_edges

    triples = [(0, 1, 0)] * 100 + [(1, 2, 0)] * 100 + [(2, 3, 1)] * 100
    train, val = split_edges(triples, val_ratio=0.4)
    assert not set(train) & set(val)
    assert len(train) + len(val) == 3


def test_supported_answers_require_correct_directed_relation_chain():
    sample = EvaluationSample(
        id="q",
        question="who directed [Film]",
        answers=["Person"],
        metadata={"dataset": "MetaQA", "question_type": "movie_to_director"},
    )
    unit = EvidenceUnit(
        id="e",
        text="Film Person",
        kind="graph_edge",
        metadata={"triple": ["person", "DIRECTED_BY", "film"]},
    )
    record = RetrievalRecord(
        system="x",
        sample_id="q",
        question=sample.question,
        context_text="Film Person",
        evidence_units=[unit],
    )
    assert evaluate_record(sample, record)["supported_answer_hit"] == 0
    unit.metadata["triple"] = ["film", "DIRECTED_BY", "person"]
    assert evaluate_record(sample, record)["supported_answer_hit"] == 1


def test_json_single_answers_and_empty_attempts_are_scored():
    sample = EvaluationSample(id="q", question="?", answers=["Alice"])
    record = RetrievalRecord(
        system="x",
        sample_id="q",
        question="?",
        context_text="",
        generated_answer='{"answers":["Alice"]}',
        details={"generation_attempted": True},
    )
    assert evaluate_record(sample, record)["exact_match"] == 1
    record.generated_answer = '{"answers":[]}'
    assert evaluate_record(sample, record)["exact_match"] == 0


def test_filtered_negatives_are_unique_true_filtered_and_not_low_id_biased():
    import numpy as np
    from src.optimized_grag.models.training import FilteredTailSampler

    sampler = FilteredTailSampler([(0, 1, 0), (0, 2, 0), (3, 4, 0)], 100)
    rng = np.random.default_rng(42)
    assert sampler.sample(0, 0, 10, rng, typed=True) == [4]
    draws = [sampler.sample(0, 0, 1, rng)[0] for _ in range(1000)]
    assert not {1, 2} & set(draws)
    assert 43 < np.mean(draws) < 57
    values = sampler.sample(0, 0, 99, rng)
    assert len(values) == len(set(values)) == 98


def test_role_revisit_and_capsule_edge_filter_in_directed_plans():
    from src.optimized_grag.retrieval.path_search import BoundedLocalPathSearcher

    nodes = [
        GraphNode(id=n, properties={"name": n}) for n in ["film1", "person", "film2"]
    ]
    edges = [
        GraphEdge(id="d1", source_id="film1", target_id="person", type="DIRECTED_BY"),
        GraphEdge(id="d2", source_id="film2", target_id="person", type="DIRECTED_BY"),
        GraphEdge(id="w2", source_id="film2", target_id="person", type="WRITTEN_BY"),
    ]
    graph = LocalGraph.from_nodes_edges(nodes, edges)
    searcher = BoundedLocalPathSearcher()
    searcher.prepare_graph(graph)
    plan = [("DIRECTED_BY", "out"), ("DIRECTED_BY", "in"), ("WRITTEN_BY", "out")]
    paths = searcher.search_plan(graph, ["film1"], plan)
    assert len(paths) == 1 and paths[0].nodes[-1].id == "person"
    assert [e.id for e in paths[0].edges] == ["d1", "d2", "w2"]
    assert not searcher.search_plan(
        graph, ["film1"], plan, allowed_edge_ids={"d1", "w2"}
    )


def test_nomic_role_prefixes_and_uncached_queries(tmp_path):
    from src.adapters.embedding import (
        EmbeddingAdapter,
        EmbeddingResult,
        CachingEmbeddingAdapter,
    )

    class Capture(EmbeddingAdapter):
        model_name = "nomic-embed-text"
        calls = []

        def embed_texts(self, texts):
            self.calls.append(list(texts))
            return EmbeddingResult(
                vectors=[[1.0] for _ in texts], model=self.model_name
            )

    delegate = Capture()
    adapter = CachingEmbeddingAdapter(
        delegate,
        cache_path=tmp_path / "emb.sqlite",
        namespace="v2",
        model_name=delegate.model_name,
        cache_queries=False,
    )
    adapter.embed_documents(["Alice"])
    adapter.embed_documents(["Alice"])
    adapter.embed_query("Alice")
    adapter.embed_query("Alice")
    assert delegate.calls == [
        ["search_document: Alice"],
        ["search_query: Alice"],
        ["search_query: Alice"],
    ]


def test_bracket_entity_does_not_create_partial_title_seeds():
    from src.g_rag.extractors import SimpleEntityRelationExtractor
    from src.helpers import Chunk

    result = SimpleEntityRelationExtractor().extract(
        Chunk(
            id="q", document_id="q", index=0, text="who starred in [King of New York]?"
        )
    )
    assert [node.id for node in result.nodes] == ["king_of_new_york"]


def test_dense_source_fusion_keeps_rendered_evidence_inside_budget():
    from src.optimized_grag.retrieval.types import SourceSnippet

    snippets = [
        SourceSnippet(id="large", text="x" * 200, score=1, capsule_id="dense"),
        SourceSnippet(
            id="small", text="Alice wrote the book.", score=0.5, capsule_id="dense"
        ),
    ]
    context = OptimizedContextBuilder(max_chars=80).build(
        query="Who wrote the book?", candidates=[], paths=[], extra_snippets=snippets
    )
    assert len(context.text) <= 80
    assert [s.id for s in context.source_snippets] == ["small"]


def test_graph_updates_refresh_directed_relation_index_without_embeddings():
    from src.optimized_grag import OptimizedGraphRAG
    from src.adapters.embedding import EmbeddingAdapter
    from src.adapters.storage.graph_store import InMemoryGraphStore
    from src.adapters.storage.vector_store import InMemoryVectorStore

    class NoEmbedding(EmbeddingAdapter):
        def embed_texts(self, texts):
            raise AssertionError("Native exact routing should not embed")

    pipeline = OptimizedGraphRAG(
        graph_store=InMemoryGraphStore(),
        vector_store=InMemoryVectorStore(),
        embedding_adapter=NoEmbedding(),
        llm=None,
        config=OptimizedGraphRAGConfig(relation_plan_artifact=None, semantic_routing=False),
    )
    pipeline.update_graph(nodes=[GraphNode(id="film"), GraphNode(id="person")])
    edge = GraphEdge(
        id="fact", source_id="film", target_id="person", type="DIRECTED_BY"
    )
    report = pipeline.update_graph(edges=[edge])
    assert report.details["path_index_refreshed"]
    paths = pipeline.path_searcher.search_plan(
        pipeline.local_graph, ["film"], [("DIRECTED_BY", "out")]
    )
    assert paths[0].nodes[-1].id == "person"


def test_explicit_abstention_is_distinct_from_empty_model_failure():
    sample = EvaluationSample(
        id="q", question="?", answers=["insufficient information"]
    )
    record = RetrievalRecord(
        system="x",
        sample_id="q",
        question="?",
        context_text="",
        generated_answer='{"answers":[]}',
        details={"generation_attempted": True},
    )
    assert evaluate_record(sample, record)["exact_match"] == 1
    record.generated_answer = '```json\n{"answers":[]}\n```'
    assert evaluate_record(sample, record)["exact_match"] == 1
    record.generated_answer = ""
    assert evaluate_record(sample, record)["exact_match"] == 0
