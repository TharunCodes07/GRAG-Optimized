from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
from latent_graphrag.adapters.datasets.fixture import TinyFixtureDatasetAdapter
from latent_graphrag.adapters.embeddings.hashing import HashingTextEmbedder
from latent_graphrag.adapters.graph_encoders.deterministic import DeterministicGraphEncoder
from latent_graphrag.adapters.graph_stores.networkx_store import NetworkXGraphStore
from latent_graphrag.adapters.partitioners.k_hop_ego import KHopEgoPartitioner
from latent_graphrag.adapters.partitioners.relation_slice import RelationSlicePartitioner
from latent_graphrag.adapters.routers.trainers import RidgeEmbeddingProjectorTrainer, SklearnMLPClassifierTrainer
from latent_graphrag.application.label_service import GoldSubgraphLabelService
from latent_graphrag.application.partition_service import PartitionService
from latent_graphrag.application.router_training_service import (
    QuestionEmbeddingService,
    RouterEvaluationService,
    RouterTrainingService,
)


def test_router_training_service_persists_and_evaluates_classifier(tmp_path):
    dataset = TinyFixtureDatasetAdapter()
    store = NetworkXGraphStore("fixture")
    triples = list(dataset.triples())
    questions = list(dataset.questions("train"))
    store.upsert_triples(triples)
    graph = store.snapshot()
    subgraphs = PartitionService([RelationSlicePartitioner(), KHopEgoPartitioner(hops=2)]).partition(graph)
    store.save_subgraph_refs(subgraphs)
    records = GoldSubgraphLabelService().build_records(questions, subgraphs, store)
    artifact_store = LocalArtifactStore(tmp_path)
    embeddings = QuestionEmbeddingService(HashingTextEmbedder(), artifact_store).build(questions, "fixture")

    trained = RouterTrainingService(artifact_store).train_mlp_classifier(
        records,
        embeddings.vectors_by_question_id,
        "fixture",
        trainer=SklearnMLPClassifierTrainer(hidden_layer_sizes=(8,), max_iter=1000),
    )
    reloaded = RouterTrainingService(artifact_store).load_router(trained.manifest)
    _manifest, metrics = RouterEvaluationService(artifact_store).evaluate(
        reloaded,
        records,
        embeddings.vectors_by_question_id,
        subgraphs,
        "fixture",
    )

    assert trained.manifest.artifact_type == "router_models"
    assert metrics.routing_top3_accuracy >= 0.5

    graph_encoder = DeterministicGraphEncoder()
    graph_encoder.fit(graph)
    graph_embeddings = graph_encoder.encode_subgraphs(graph, subgraphs)
    projector = RouterTrainingService(artifact_store).train_embedding_projector(
        records,
        embeddings.vectors_by_question_id,
        graph_embeddings,
        "fixture",
        trainer=RidgeEmbeddingProjectorTrainer(),
    )
    _projector_manifest, projector_metrics = RouterEvaluationService(artifact_store).evaluate(
        projector.router,
        records,
        embeddings.vectors_by_question_id,
        subgraphs,
        "fixture_projector",
    )
    assert projector.manifest.artifact_id.startswith("router_models/fixture_embedding_projector")
    assert projector_metrics.routing_top3_accuracy >= 0.5
