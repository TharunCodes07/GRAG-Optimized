from __future__ import annotations

import re
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Optional

from logger import get_logger
from src.helpers.qa_prompt import evidence_qa_prompt, QA_PROMPT_VERSION
from src.adapters.embedding import EmbeddingAdapter
from src.adapters.llm import LLM
from src.adapters.storage.graph_store import GraphEdge, GraphNode, GraphStore
from src.adapters.storage.vector_store import VectorDocument, VectorStore
from src.compute_eval import ComputeTracker, NoopComputeTracker
from src.g_rag.extractors import EntityRelationExtractor, SimpleEntityRelationExtractor
from src.helpers import Chunk, Document, normalize_documents
from src.optimized_grag.config import OptimizedGraphRAGConfig
from src.optimized_grag.graph import LocalGraph
from src.optimized_grag.graph_construction import (
    DocumentGraphConstructor,
    GraphConstructionConfig,
)
from src.optimized_grag.graph_updates import (
    GraphUpdateConfig,
    GraphUpdateManager,
    GraphUpdateReport,
)
from pathlib import Path
from src.optimized_grag.models.relation_plan import RelationPlanModel
from src.optimized_grag.models import FeatureStructuralEncoder, StructuralEncoder
from src.optimized_grag.partitioning import (
    CapsuleCandidate,
    CapsuleConstructionPipeline,
)
from src.optimized_grag.partitioning.types import relation_label
from src.optimized_grag.retrieval import (
    BoundedLocalPathSearcher,
    CapsuleIndex,
    CapsuleRouter,
    CapsuleScoreWeights,
    EvidencePath,
    OptimizedContextBuilder,
    SourceSnippet,
)

# Relation vocabularies above this size are entity-like labels, not a schema;
# embedding them per index build would not pay off.
_MAX_EMBEDDED_RELATIONS = 2000
from src.optimized_grag.types import OptimizedIndexingReport


@dataclass(slots=True)
class OptimizedRetrievedContext:
    question: str
    selected_capsules: list[CapsuleCandidate]
    evidence_paths: list[EvidencePath]
    source_snippets: list[SourceSnippet]
    context_text: str
    seed_node_ids: list[str]
    details: dict[str, Any] = field(default_factory=dict)
    # Every endpoint path of an executed relation plan (not truncated to the
    # rendered evidence_paths); symbolic answers are read from here.
    answer_paths: list[EvidencePath] = field(default_factory=list)


@dataclass(slots=True)
class OptimizedGraphRAGAnswer:
    question: str
    answer: str
    context: OptimizedRetrievedContext
    usage: dict[str, Any] = field(default_factory=dict)


class OptimizedGraphRAG:
    """Hierarchical capsule GraphRAG with bounded local path search."""

    def __init__(
        self,
        *,
        graph_store: GraphStore,
        vector_store: VectorStore,
        embedding_adapter: EmbeddingAdapter,
        llm: LLM,
        extractor: Optional[EntityRelationExtractor] = None,
        config: Optional[OptimizedGraphRAGConfig] = None,
        instrumentation: Optional[ComputeTracker] = None,
        structural_encoder: Optional[StructuralEncoder] = None,
    ) -> None:
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.embedding_adapter = embedding_adapter
        self.llm = llm
        self.extractor = extractor or SimpleEntityRelationExtractor()
        self.config = config or OptimizedGraphRAGConfig()
        if self.config.retrieval_scope not in {
            "capsules",
            "capsules_with_portals",
            "full_graph",
        }:
            raise ValueError("Unknown retrieval scope")
        self.instrumentation = instrumentation or NoopComputeTracker()
        self.structural_encoder = structural_encoder or FeatureStructuralEncoder()
        construction_config = GraphConstructionConfig(
            chunk_size=self.config.chunk_size,
            chunk_overlap=self.config.chunk_overlap,
            use_native_graph=False,
        )
        self.graph_constructor = DocumentGraphConstructor(
            config=construction_config,
            extractor=self.extractor,
            instrumentation=self.instrumentation,
        )
        self.local_graph = LocalGraph()
        artifact = self.config.relation_plan_artifact
        self.relation_planner = (
            RelationPlanModel(artifact)
            if artifact
            and Path(artifact).with_suffix(".npz").exists()
            and Path(artifact).with_suffix(".json").exists()
            else None
        )
        self.native_graph_only = False
        self._relation_types: list[str] = []
        self._relation_matrix: Any = None
        score_weights = CapsuleScoreWeights.from_config(self.config)
        self.capsule_index = CapsuleIndex(
            structural_encoder=self.structural_encoder,
            weights=score_weights,
            max_reserved_seed_capsules=self.config.max_reserved_seed_capsules,
            exact_seed_semantic_weight=self.config.exact_seed_semantic_weight,
        )
        self.capsule_pipeline = CapsuleConstructionPipeline(
            config=self.config,
            instrumentation=self.instrumentation,
        )
        self.router = CapsuleRouter(
            capsule_index=self.capsule_index,
            structural_encoder=self.structural_encoder,
            weights=score_weights,
            max_reserved_seed_capsules=self.config.max_reserved_seed_capsules,
        )
        self.path_searcher = BoundedLocalPathSearcher(
            max_merged_nodes=self.config.max_merged_nodes,
            max_candidate_paths=self.config.max_candidate_paths,
            max_path_length=self.config.max_path_length,
            final_paths=self.config.final_paths_to_llm,
            max_seed_neighbors=self.config.max_seed_neighbors,
            seed_expansion_depth=self.config.seed_expansion_depth,
            max_seed_expansion_nodes=self.config.max_seed_expansion_nodes,
            direct_seed_path_search=self.config.direct_seed_path_search,
        )
        self.context_builder = OptimizedContextBuilder(
            max_chars=self.config.max_context_chars,
            snippets_per_capsule=self.config.snippets_per_capsule,
            max_source_snippets=self.config.max_source_snippets,
            dense_weight=self.config.snippet_dense_weight,
            source_fusion_mode=self.config.source_fusion_mode,
        )
        self.graph_updater = GraphUpdateManager(
            local_graph=self.local_graph,
            graph_store=self.graph_store,
            vector_store=self.vector_store,
            embedding_adapter=self.embedding_adapter,
            capsule_pipeline=self.capsule_pipeline,
            capsule_index=self.capsule_index,
            extractor=self.extractor,
            config=GraphUpdateConfig(construction=construction_config),
            instrumentation=self.instrumentation,
        )
        self._logger = get_logger(__name__)

    def index_documents(
        self,
        documents: Iterable[Document | dict[str, Any] | str],
        *,
        extra_graph_nodes: Optional[list[GraphNode]] = None,
        extra_graph_edges: Optional[list[GraphEdge]] = None,
    ) -> OptimizedIndexingReport:
        normalized_documents = normalize_documents(documents)
        report = OptimizedIndexingReport(documents=len(normalized_documents))

        if extra_graph_nodes:
            self._add_graph_nodes(extra_graph_nodes)
            report.graph_nodes += len(extra_graph_nodes)
        if extra_graph_edges:
            self._add_graph_edges(extra_graph_edges)
            report.graph_edges += len(extra_graph_edges)

        if normalized_documents:
            construction = self.graph_constructor.from_documents(normalized_documents)
            if construction.report is not None:
                report.chunks = construction.report.chunks
                report.details["graph_construction"] = construction.report.to_dict()

            vector_documents: list[VectorDocument] = []
            report.graph_nodes += len(construction.nodes)
            report.graph_edges += len(construction.edges)
            self._add_graph_nodes(construction.nodes)
            self._add_graph_edges(construction.edges)
            for chunk_graph in construction.chunk_graphs:
                vector_documents.append(
                    self._chunk_to_vector_document(chunk_graph.chunk, chunk_graph.nodes)
                )

            if vector_documents:
                with self.instrumentation.track(
                    "optimized.embed_chunks", {"chunks": len(vector_documents)}
                ):
                    vectors = self.embedding_adapter.embed_documents(
                        [document.text for document in vector_documents]
                    ).vectors
                for document, vector in zip(vector_documents, vectors):
                    document.vector = vector
                with self.instrumentation.track(
                    "optimized.upsert_vectors", {"vectors": len(vector_documents)}
                ):
                    self.vector_store.upsert_many(vector_documents)
                report.vectors = len(vector_documents)

        self.rebuild_capsules(report)
        self._logger.info(
            "optimized_grag indexed documents=%s chunks=%s nodes=%s edges=%s capsules=%s",
            report.documents,
            report.chunks,
            report.graph_nodes,
            report.graph_edges,
            report.capsules,
        )
        return report

    def index_dataset_bundle(
        self,
        bundle: Any,
        *,
        include_documents: bool = True,
    ) -> OptimizedIndexingReport:
        """Index a bundle, optionally building capsules from its native graph only."""
        return self.index_documents(
            bundle.documents if include_documents else [],
            extra_graph_nodes=list(getattr(bundle, "graph_nodes", []) or []),
            extra_graph_edges=list(getattr(bundle, "graph_edges", []) or []),
        )

    def update_documents(
        self,
        documents: Iterable[Document | dict[str, Any] | str],
        *,
        dataset_name: str = "documents",
        config: GraphUpdateConfig | None = None,
    ) -> GraphUpdateReport:
        report = self.graph_updater.apply_documents(
            documents,
            dataset_name=dataset_name,
            config=config,
        )
        self._refresh_after_update(report)
        return report

    def update_graph(
        self,
        *,
        nodes: Iterable[GraphNode] = (),
        edges: Iterable[GraphEdge] = (),
        config: GraphUpdateConfig | None = None,
    ) -> GraphUpdateReport:
        report = self.graph_updater.apply_graph(nodes=nodes, edges=edges, config=config)
        self._refresh_after_update(report)
        return report

    def _refresh_after_update(self, report):
        self.native_graph_only = not any(
            "Chunk" in n.labels for n in self.local_graph.nodes.values()
        )
        self.path_searcher.prepare_graph(self.local_graph)
        self._build_relation_semantics()
        report.details["path_index_refreshed"] = True

    def rebuild_capsules(self, report: OptimizedIndexingReport | None = None) -> None:
        self.native_graph_only = not any(
            "Chunk" in n.labels for n in self.local_graph.nodes.values()
        )
        with self.instrumentation.track(
            "optimized.rebuild_capsules",
            {
                "nodes": len(self.local_graph.nodes),
                "edges": len(self.local_graph.edges),
            },
        ):
            result = self.capsule_pipeline.build(self.local_graph)
        artifact_match_rate = None
        bind_capsules = getattr(self.structural_encoder, "bind_capsules", None)
        if callable(bind_capsules):
            artifact_match_rate = bind_capsules(result.capsules)
        with self.instrumentation.track(
            "optimized.index_capsules", {"capsules": len(result.capsules)}
        ):
            self.capsule_index.build(
                capsules=result.capsules,
                embedding_adapter=self.embedding_adapter,
                supergraph=result.supergraph,
                semantic_routing=self._semantic_routing_enabled(),
            )
        with self.instrumentation.track("optimized.embed_relations"):
            self._build_relation_semantics()
        with self.instrumentation.track(
            "optimized.prepare_path_index",
            {
                "nodes": len(self.local_graph.nodes),
                "edges": len(self.local_graph.edges),
            },
        ):
            indexed_edges = None
            if self.config.retrieval_scope != "full_graph":
                indexed_edges = {
                    e.id for c in result.capsules for e in c.edges
                } | result.supergraph.portal_edge_ids
                if indexed_edges != set(self.local_graph.edges):
                    raise RuntimeError(
                        "Capsules plus portals do not cover the authoritative graph"
                    )
            self.path_searcher.prepare_graph(self.local_graph, edge_ids=indexed_edges)
        if report is not None:
            report.capsules = len(result.capsules)
            report.capsule_edges = (
                sum(
                    len(neighbors) for neighbors in result.supergraph.adjacency.values()
                )
                // 2
            )
            report.details["capsule_build"] = result.metadata
            report.details["capsule_index"] = {
                "retrieval_mode": self.capsule_index.retrieval_mode,
                "structural_space_enabled": self.capsule_index.structural_space_enabled,
                "embedded_relation_types": len(self._relation_types)
                if self._relation_matrix is not None
                else 0,
                "summary_embeddings_skipped": (
                    self.capsule_index.retrieval_mode.startswith("trained_")
                    or self.capsule_index.retrieval_mode == "exact_entity_only"
                ),
            }
            if artifact_match_rate is not None:
                report.details["trained_capsule_match_rate"] = artifact_match_rate
                report.details["trained_structural_space_enabled"] = bool(
                    getattr(self.structural_encoder, "structural_vectors_enabled", False)
                )
                report.details["trained_query_projection_enabled"] = bool(
                    getattr(self.structural_encoder, "trained_space_enabled", False)
                )
                report.details["runtime_capsule_fingerprint"] = getattr(
                    self.structural_encoder, "runtime_fingerprint", None
                )
                report.details["artifact_capsule_fingerprint"] = getattr(
                    self.structural_encoder, "artifact_fingerprint", None
                )

    def retrieve(self, question: str) -> OptimizedRetrievedContext:
        metric_start = len(getattr(self.instrumentation, "metrics", []))
        query_chunk = Chunk(id="query", document_id="query", text=question, index=0)

        with self.instrumentation.track(
            "optimized.extract_query_entities", {"chars": len(question)}
        ):
            extraction = self.extractor.extract(query_chunk)
        query_entities = [
            node.properties.get("name") or node.id for node in extraction.nodes
        ]
        seed_node_ids = [
            node.id for node in extraction.nodes if node.id in self.local_graph.nodes
        ]

        with self.instrumentation.track(
            "optimized.embed_query", {"chars": len(question)}
        ):
            query_vector = (
                self.embedding_adapter.embed_query(question)
                if self._semantic_routing_enabled() or not self.native_graph_only
                else []
            )
        relation_semantic = self._relation_semantic(query_vector)

        with self.instrumentation.track(
            "optimized.route_capsules",
            {"candidates": self.config.first_stage_candidate_capsules},
        ):
            if (
                self.native_graph_only
                and self.config.exact_seed_capsule_routing
                and seed_node_ids
            ):
                selected_capsules = self.capsule_index.exact_seed_candidates(
                    seed_node_ids=seed_node_ids,
                    limit=self.config.top_k_capsules,
                    query_vector=query_vector,
                )
                capsule_route_mode = "exact_seed_inverted_index"
            else:
                selected_capsules = self.router.route(
                    query=question,
                    query_vector=query_vector,
                    query_entities=[str(entity) for entity in query_entities],
                    seed_node_ids=seed_node_ids,
                    first_stage_limit=self.config.first_stage_candidate_capsules,
                    top_k=self.config.top_k_capsules,
                )
                capsule_route_mode = self.capsule_index.retrieval_mode

        with self.instrumentation.track(
            "optimized.bounded_path_search", {"capsules": len(selected_capsules)}
        ):
            planned = (
                self.relation_planner.predict(question, 1)
                if self.relation_planner and self.native_graph_only and seed_node_ids
                else []
            )
            paths = []
            answer_paths: list[EvidencePath] = []
            allowed_edges = None
            if self.config.retrieval_scope == "capsules":
                allowed_edges = {
                    e.id for c in selected_capsules for e in c.capsule.edges
                }
            if planned and planned[0][1] >= self.config.plan_confidence_threshold:
                answer_paths = self.path_searcher.plan_paths(
                    self.local_graph,
                    seed_node_ids,
                    planned[0][0],
                    confidence=planned[0][1],
                    allowed_edge_ids=allowed_edges,
                )
                paths = self.path_searcher.select_plan_paths(
                    answer_paths, seed_node_ids, planned[0][0]
                )
            if not paths and (
                self.native_graph_only or self.config.document_path_search
            ):
                paths = self.path_searcher.search(
                    capsules=[candidate.capsule for candidate in selected_capsules],
                    seed_node_ids=seed_node_ids,
                    query_terms=_query_terms(question),
                    seed_graph=self.local_graph
                    if self.config.retrieval_scope != "capsules"
                    else None,
                    relation_semantic=relation_semantic,
                )
            elif not self.native_graph_only and not self.config.document_path_search:
                # Co-occurrence paths are not semantic facts. Document QA uses
                # capsule membership and source text without enumerating these walks.
                self.path_searcher.last_search_mode = "document_sources"

        dense_snippets = []
        if query_vector and not self.native_graph_only:
            with self.instrumentation.track("optimized.dense_sources"):
                for hit in self.vector_store.search(
                    query_vector, limit=self.config.dense_source_candidates
                ):
                    doc = hit.document
                    dense_snippets.append(
                        SourceSnippet(
                            id=doc.id,
                            text=" ".join(doc.text.split()),
                            score=hit.score,
                            capsule_id="dense",
                            document_id=doc.metadata.get("document_id"),
                            chunk_id=doc.id,
                            metadata=dict(doc.metadata),
                        )
                    )
        with self.instrumentation.track(
            "optimized.build_context", {"paths": len(paths)}
        ):
            built_context = self.context_builder.build(
                query=question,
                candidates=selected_capsules,
                paths=paths,
                extra_snippets=dense_snippets,
                dense_scorer=(
                    (lambda ids: self.vector_store.score_ids(query_vector, ids))
                    if query_vector and not self.native_graph_only
                    else None
                ),
            )

        return OptimizedRetrievedContext(
            question=question,
            selected_capsules=selected_capsules,
            evidence_paths=built_context.paths,
            source_snippets=built_context.source_snippets,
            context_text=built_context.text,
            seed_node_ids=seed_node_ids,
            answer_paths=answer_paths,
            details={
                "stage_ms": {
                    m.stage: m.elapsed_ms
                    for m in getattr(self.instrumentation, "metrics", [])[metric_start:]
                },
                "query_entities": query_entities,
                "candidate_capsules": self.config.first_stage_candidate_capsules,
                "top_k_capsules": self.config.top_k_capsules,
                "capsule_retrieval_mode": self.capsule_index.retrieval_mode,
                "capsule_route_mode": capsule_route_mode,
                "selected_capsule_ids": [
                    candidate.capsule.id for candidate in selected_capsules
                ],
                "matched_seed_ids": sorted(
                    {
                        seed_id
                        for candidate in selected_capsules
                        for seed_id in (
                            candidate.metadata.get("matched_seed_ids") or []
                        )
                    }
                ),
                "ranked_source_ids": [
                    snippet.document_id or snippet.chunk_id or snippet.id
                    for snippet in built_context.source_snippets
                ],
                "retrieval_scope": self.config.retrieval_scope,
                "portal_edges_rendered": len(
                    {e.id for p in built_context.paths for e in p.edges}
                    & self.capsule_index.supergraph.portal_edge_ids
                ),
                "path_search_mode": self.path_searcher.last_search_mode,
                "candidate_paths": len(paths),
                "relation_plan_confidence": planned[0][1] if planned else None,
                "query_embedding_skipped": not bool(query_vector),
                "semantic_routing": self._semantic_routing_enabled(),
                "relation_semantic": relation_semantic,
                "answer_paths": len(answer_paths),
                "rendered_paths": len(built_context.paths),
            },
        )

    def answer(self, question: str) -> OptimizedGraphRAGAnswer:
        context = self.retrieve(question)
        if (
            self.config.answer_mode in {"auto", "symbolic"}
            and self.native_graph_only
            and context.details.get("path_search_mode") == "learned_directed_plan"
        ):
            answers = sorted(
                {
                    str(path.nodes[-1].properties.get("name") or path.nodes[-1].id)
                    for path in (context.answer_paths or context.evidence_paths)
                    if path.nodes
                }
            )
            context.details["answer_mode"] = "learned_plan_symbolic_execution"
            return OptimizedGraphRAGAnswer(
                question=question,
                answer=json.dumps({"answers": answers}),
                context=context,
                usage={"llm_calls": 0},
            )
        if self.config.answer_mode == "symbolic":
            context.details["answer_mode"] = "symbolic_abstention"
            return OptimizedGraphRAGAnswer(
                question=question,
                answer=json.dumps({"answers": []}),
                context=context,
                usage={"llm_calls": 0},
            )
        context.details["answer_mode"] = "llm"
        prompt = evidence_qa_prompt(
            question,
            context.context_text,
            answer_cardinality=self.config.answer_cardinality,
        )
        with self.instrumentation.track(
            "optimized.generate_answer", {"context_chars": len(context.context_text)}
        ):
            response = self.llm.generate(
                prompt, system_prompt=self.config.system_prompt
            )
        return OptimizedGraphRAGAnswer(
            question=question,
            answer=response.text,
            context=context,
            usage={
                "llm": response.usage,
                "answer_prompt_version": QA_PROMPT_VERSION,
                "answer_cardinality": self.config.answer_cardinality,
                "retrieval_stage_ms": context.details.get("stage_ms", {}),
            },
        )

    def _semantic_routing_enabled(self) -> bool:
        # Dense document retrieval still embeds its query independently of
        # capsule semantics. Honour this switch for reproducible ablations.
        return bool(self.config.semantic_routing)

    def _build_relation_semantics(self) -> None:
        """Embed each distinct relation label once (e.g. 9 for MetaQA)."""
        self._relation_types = []
        self._relation_matrix = None
        if (
            not self._semantic_routing_enabled()
            or self.config.relation_semantic_weight <= 0
        ):
            return
        relation_types = sorted(
            {str(edge.type) for edge in self.local_graph.edges.values()}
        )
        if len(relation_types) < 2 or len(relation_types) > _MAX_EMBEDDED_RELATIONS:
            return
        import numpy as np

        vectors = self.embedding_adapter.embed_documents(
            [f"relation: {relation_label(relation)}" for relation in relation_types]
        ).vectors
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape[0] != len(relation_types):
            return
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        self._relation_types = relation_types
        self._relation_matrix = matrix / norms

    def _relation_semantic(self, query_vector: list[float]) -> dict[str, float]:
        """Weighted query/relation similarity, min-max rescaled over relations."""
        if self._relation_matrix is None or not query_vector:
            return {}
        import numpy as np

        query = np.asarray(query_vector, dtype=np.float32)
        if query.ndim != 1 or query.shape[0] != self._relation_matrix.shape[1]:
            return {}
        norm = float(np.linalg.norm(query))
        if norm == 0.0:
            return {}
        scores = self._relation_matrix @ (query / norm)
        low, high = float(scores.min()), float(scores.max())
        if high - low <= 1e-9:
            return {}
        weight = self.config.relation_semantic_weight
        return {
            relation: round(weight * (float(score) - low) / (high - low), 4)
            for relation, score in zip(self._relation_types, scores)
        }

    def _add_graph_nodes(self, nodes: list[GraphNode]) -> None:
        self.local_graph.add_nodes(nodes)
        self.graph_store.upsert_nodes(nodes)

    def _add_graph_edges(self, edges: list[GraphEdge]) -> None:
        self.local_graph.add_edges(edges)
        self.graph_store.upsert_edges(edges)

    def _chunk_to_vector_document(
        self, chunk: Chunk, nodes: list[GraphNode]
    ) -> VectorDocument:
        return VectorDocument(
            id=chunk.id,
            vector=[],
            text=chunk.text,
            metadata={
                **chunk.metadata,
                "document_id": chunk.document_id,
                "chunk_index": chunk.index,
                "entity_ids": [node.id for node in nodes],
            },
        )


def _query_terms(question: str) -> set[str]:
    return {match.group(0).lower() for match in re.finditer(r"[A-Za-z0-9_]+", question)}
