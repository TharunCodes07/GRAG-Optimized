from __future__ import annotations

from dataclasses import dataclass

from latent_graphrag.core.entities import GraphSnapshot, SubgraphRef
from latent_graphrag.core.ports import ArtifactStorePort, GraphEncoderPort
from latent_graphrag.core.versioning import ArtifactManifest, stable_json_hash


@dataclass(frozen=True)
class GraphEncoderArtifacts:
    model_manifest: ArtifactManifest
    subgraph_embeddings_manifest: ArtifactManifest
    subgraph_embeddings: dict[str, list[float]]
    metrics: dict[str, float]


class GraphEncoderTrainingService:
    def __init__(self, artifact_store: ArtifactStorePort) -> None:
        self.artifact_store = artifact_store

    def train_and_encode(
        self,
        encoder: GraphEncoderPort,
        graph: GraphSnapshot,
        subgraphs: list[SubgraphRef],
        name: str,
    ) -> GraphEncoderArtifacts:
        metrics = encoder.fit(graph)
        model_manifest = self.artifact_store.write_bytes(
            "graph_encoder_models",
            f"{name}_{encoder.name}",
            encoder.dump(),
            metadata={
                "provider": encoder.name,
                "metrics": metrics,
                "params": {"encoder_version": encoder.version},
                "config_hash": stable_json_hash(
                    {
                        "graph_snapshot_id": graph.id,
                        "encoder": encoder.version,
                    }
                ),
            },
        )
        embeddings = encoder.encode_subgraphs(graph, subgraphs)
        embedding_manifest = self.artifact_store.write_json(
            "subgraph_embeddings",
            f"{name}_{encoder.name}",
            [
                {"subgraph_id": subgraph_id, "embedding": vector}
                for subgraph_id, vector in embeddings.items()
            ],
            metadata={
                "provider": encoder.name,
                "params": {"encoder_version": encoder.version},
                "depends_on": [
                    {
                        "artifact_id": model_manifest.artifact_id,
                        "artifact_type": model_manifest.artifact_type,
                        "content_hash": model_manifest.content_hash,
                    }
                ],
            },
        )
        return GraphEncoderArtifacts(
            model_manifest=model_manifest,
            subgraph_embeddings_manifest=embedding_manifest,
            subgraph_embeddings=embeddings,
            metrics=metrics,
        )
