import math

import pytest

from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
from latent_graphrag.adapters.datasets.fixture import TinyFixtureDatasetAdapter
from latent_graphrag.adapters.graph_encoders.deterministic import DeterministicGraphEncoder
from latent_graphrag.adapters.partitioners.k_hop_ego import KHopEgoPartitioner
from latent_graphrag.adapters.partitioners.relation_slice import RelationSlicePartitioner
from latent_graphrag.application.graph_encoder_service import GraphEncoderTrainingService
from latent_graphrag.application.partition_service import PartitionService
from latent_graphrag.core.entities import GraphSnapshot


def test_deterministic_graph_encoder_produces_normalized_embeddings(tmp_path):
    graph, subgraphs = _fixture_graph()
    result = GraphEncoderTrainingService(LocalArtifactStore(tmp_path)).train_and_encode(
        DeterministicGraphEncoder(),
        graph,
        subgraphs,
        "fixture",
    )

    assert result.model_manifest.artifact_type == "graph_encoder_models"
    assert set(result.subgraph_embeddings) == {ref.id for ref in subgraphs}
    assert all(math.isclose(_norm(vector), 1.0, rel_tol=1e-5) for vector in result.subgraph_embeddings.values())


def test_rgcn_graph_encoder_trains_serializes_and_reloads(tmp_path):
    pytest.importorskip("torch")
    from latent_graphrag.adapters.graph_encoders.rgcn import RGCNConfig, RGCNGraphEncoder

    graph, subgraphs = _fixture_graph()
    encoder = RGCNGraphEncoder(
        RGCNConfig(
            embedding_dim=8,
            hidden_dim=8,
            dropout=0.0,
            epochs=3,
            learning_rate=0.02,
            negative_samples_per_positive=1,
            max_edges_per_epoch=None,
            device="cpu",
        )
    )
    result = GraphEncoderTrainingService(LocalArtifactStore(tmp_path)).train_and_encode(
        encoder,
        graph,
        subgraphs,
        "fixture",
    )
    reloaded = RGCNGraphEncoder.load(LocalArtifactStore(tmp_path).read_bytes(result.model_manifest))
    reloaded_embeddings = reloaded.encode_subgraphs(graph, subgraphs)

    assert result.metrics["epoch"] == 3.0
    assert result.metrics["node_count"] == 5.0
    assert set(reloaded_embeddings) == set(result.subgraph_embeddings)
    expected_dimension = 2 * 8 + 3 + 4
    assert all(len(vector) == expected_dimension for vector in reloaded_embeddings.values())


def _fixture_graph():
    triples = list(TinyFixtureDatasetAdapter().triples())
    graph = GraphSnapshot(
        id="graph_snapshot/fixture/test",
        triples=triples,
        metadata={"node_count": 5, "edge_count": 4},
    )
    subgraphs = PartitionService([RelationSlicePartitioner(), KHopEgoPartitioner(hops=1)]).partition(graph)
    return graph, subgraphs


def _norm(vector):
    return math.sqrt(sum(value * value for value in vector))
