from __future__ import annotations

import io
import math
import random
from collections.abc import Sequence
from dataclasses import asdict, dataclass

from latent_graphrag.core.entities import GraphSnapshot, SubgraphRef
from latent_graphrag.core.errors import ProviderConfigurationError

try:
    import torch
    from torch import Tensor, nn
    from torch.nn import functional as F
except ImportError as exc:  # pragma: no cover - exercised only without ML extras
    raise ProviderConfigurationError("Install the ml extra to use RGCNGraphEncoder.") from exc


@dataclass(frozen=True)
class RGCNConfig:
    embedding_dim: int = 64
    hidden_dim: int = 64
    dropout: float = 0.1
    epochs: int = 10
    learning_rate: float = 1e-3
    weight_decay: float = 0.0
    negative_samples_per_positive: int = 1
    max_edges_per_epoch: int | None = 50_000
    seed: int = 42
    device: str = "auto"


class RGCNLayer(nn.Module):
    def __init__(self, in_dim: int, out_dim: int, relation_count: int) -> None:
        super().__init__()
        self.weight = nn.Parameter(torch.empty(relation_count, in_dim, out_dim))
        self.self_loop = nn.Linear(in_dim, out_dim, bias=False)
        self.bias = nn.Parameter(torch.zeros(out_dim))
        nn.init.xavier_uniform_(self.weight)
        nn.init.xavier_uniform_(self.self_loop.weight)

    def forward(self, x: Tensor, edge_index: Tensor, edge_type: Tensor) -> Tensor:
        output = torch.zeros(x.size(0), self.weight.size(2), device=x.device, dtype=x.dtype)
        destination_degree = torch.zeros(x.size(0), device=x.device, dtype=x.dtype)

        for relation_id in range(self.weight.size(0)):
            mask = edge_type == relation_id
            if not torch.any(mask):
                continue
            source = edge_index[0, mask]
            destination = edge_index[1, mask]
            messages = x[source] @ self.weight[relation_id]
            output.index_add_(0, destination, messages)
            destination_degree.index_add_(0, destination, torch.ones_like(destination, dtype=x.dtype))

        output = output / destination_degree.clamp_min(1.0).unsqueeze(1)
        return output + self.self_loop(x) + self.bias


class RGCNDistMultModel(nn.Module):
    def __init__(
        self,
        node_count: int,
        relation_count: int,
        embedding_dim: int,
        hidden_dim: int,
        dropout: float,
    ) -> None:
        super().__init__()
        self.node_embedding = nn.Embedding(node_count, embedding_dim)
        self.conv1 = RGCNLayer(embedding_dim, hidden_dim, relation_count * 2)
        self.conv2 = RGCNLayer(hidden_dim, embedding_dim, relation_count * 2)
        self.relation_embedding = nn.Embedding(relation_count, embedding_dim)
        self.dropout = dropout
        nn.init.xavier_uniform_(self.node_embedding.weight)
        nn.init.xavier_uniform_(self.relation_embedding.weight)

    def encode(self, edge_index: Tensor, edge_type: Tensor) -> Tensor:
        x = self.node_embedding.weight
        x = self.conv1(x, edge_index, edge_type)
        x = F.relu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        return self.conv2(x, edge_index, edge_type)

    def score(self, node_embeddings: Tensor, triples: Tensor) -> Tensor:
        subject = node_embeddings[triples[:, 0]]
        relation = self.relation_embedding(triples[:, 1])
        object_ = node_embeddings[triples[:, 2]]
        return (subject * relation * object_).sum(dim=1)


class RGCNGraphEncoder:
    name = "rgcn_distmult"
    version = "rgcn_distmult/v1"

    def __init__(self, config: RGCNConfig | None = None) -> None:
        self.config = config or RGCNConfig()
        self.metrics: dict[str, float] = {}

    def fit(self, graph: GraphSnapshot) -> dict[str, float]:
        if not graph.triples:
            raise ValueError("R-GCN training requires at least one graph triple")
        self._set_seed(self.config.seed)
        self.entity_to_id = {
            entity: idx
            for idx, entity in enumerate(sorted({value for triple in graph.triples for value in (triple.subject, triple.object)}))
        }
        self.relation_to_id = {
            relation: idx
            for idx, relation in enumerate(sorted({triple.relation for triple in graph.triples}))
        }
        self.graph_snapshot_id = graph.id
        self.device = self._resolve_device(self.config.device)
        triples = torch.tensor(
            [
                [self.entity_to_id[t.subject], self.relation_to_id[t.relation], self.entity_to_id[t.object]]
                for t in graph.triples
            ],
            dtype=torch.long,
            device=self.device,
        )
        message_edges, message_types = self._message_graph(triples)
        self.model = RGCNDistMultModel(
            node_count=len(self.entity_to_id),
            relation_count=len(self.relation_to_id),
            embedding_dim=self.config.embedding_dim,
            hidden_dim=self.config.hidden_dim,
            dropout=self.config.dropout,
        ).to(self.device)
        optimizer = torch.optim.Adam(
            self.model.parameters(),
            lr=self.config.learning_rate,
            weight_decay=self.config.weight_decay,
        )

        for epoch in range(self.config.epochs):
            self.model.train()
            optimizer.zero_grad(set_to_none=True)
            node_embeddings = self.model.encode(message_edges, message_types)
            positive = self._sample_positive(triples, epoch)
            negative = self._negative_sample(positive, len(self.entity_to_id))
            positive_scores = self.model.score(node_embeddings, positive)
            negative_scores = self.model.score(node_embeddings, negative)
            labels = torch.cat((torch.ones_like(positive_scores), torch.zeros_like(negative_scores)))
            scores = torch.cat((positive_scores, negative_scores))
            loss = F.binary_cross_entropy_with_logits(scores, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            optimizer.step()

            self.metrics = {
                "epoch": float(epoch + 1),
                "train_loss": float(loss.detach().cpu()),
                "positive_score": float(torch.sigmoid(positive_scores).mean().detach().cpu()),
                "negative_score": float(torch.sigmoid(negative_scores).mean().detach().cpu()),
                "trained_edge_count": float(len(positive)),
            }

        self.model.eval()
        with torch.no_grad():
            self.node_embeddings = self.model.encode(message_edges, message_types).detach().cpu()
            self.relation_embeddings = self.model.relation_embedding.weight.detach().cpu()
        self.metrics.update(
            {
                "node_count": float(len(self.entity_to_id)),
                "relation_count": float(len(self.relation_to_id)),
                "embedding_dim": float(self.config.embedding_dim),
            }
        )
        return dict(self.metrics)

    def encode_subgraphs(
        self,
        graph: GraphSnapshot,
        subgraphs: Sequence[SubgraphRef],
    ) -> dict[str, list[float]]:
        if not hasattr(self, "node_embeddings"):
            raise RuntimeError("Call fit() or load() before encoding subgraphs")
        edge_to_triple = {triple.edge_id: triple for triple in graph.triples}
        relation_count = len(self.relation_to_id)
        results: dict[str, list[float]] = {}

        for ref in subgraphs:
            node_ids = [self.entity_to_id[node] for node in ref.node_ids if node in self.entity_to_id]
            if node_ids:
                vectors = self.node_embeddings[node_ids]
                mean_vector = vectors.mean(dim=0).tolist()
                max_vector = vectors.max(dim=0).values.tolist()
            else:
                mean_vector = [0.0] * self.config.embedding_dim
                max_vector = [0.0] * self.config.embedding_dim

            relation_histogram = [0.0] * relation_count
            for edge_id in ref.edge_ids:
                triple = edge_to_triple.get(edge_id)
                if triple is not None:
                    relation_histogram[self.relation_to_id[triple.relation]] += 1.0
            relation_total = sum(relation_histogram) or 1.0
            relation_histogram = [value / relation_total for value in relation_histogram]
            structural = [
                math.log1p(len(ref.node_ids)),
                math.log1p(len(ref.edge_ids)),
                len(ref.edge_ids) / max(len(ref.node_ids), 1),
                sum(value > 0 for value in relation_histogram) / max(relation_count, 1),
            ]
            results[ref.id] = _normalize([*mean_vector, *max_vector, *relation_histogram, *structural])
        return results

    def dump(self) -> bytes:
        if not hasattr(self, "model") or not hasattr(self, "node_embeddings"):
            raise RuntimeError("Call fit() before serializing the R-GCN")
        buffer = io.BytesIO()
        torch.save(
            {
                "name": self.name,
                "version": self.version,
                "config": asdict(self.config),
                "entity_to_id": self.entity_to_id,
                "relation_to_id": self.relation_to_id,
                "graph_snapshot_id": self.graph_snapshot_id,
                "model_state": self.model.state_dict(),
                "node_embeddings": self.node_embeddings,
                "relation_embeddings": self.relation_embeddings,
                "metrics": self.metrics,
            },
            buffer,
        )
        return buffer.getvalue()

    @classmethod
    def load(cls, payload: bytes) -> "RGCNGraphEncoder":
        state = torch.load(io.BytesIO(payload), map_location="cpu")
        encoder = cls(RGCNConfig(**state["config"]))
        encoder.entity_to_id = state["entity_to_id"]
        encoder.relation_to_id = state["relation_to_id"]
        encoder.graph_snapshot_id = state["graph_snapshot_id"]
        encoder.metrics = state["metrics"]
        encoder.device = torch.device("cpu")
        encoder.model = RGCNDistMultModel(
            node_count=len(encoder.entity_to_id),
            relation_count=len(encoder.relation_to_id),
            embedding_dim=encoder.config.embedding_dim,
            hidden_dim=encoder.config.hidden_dim,
            dropout=encoder.config.dropout,
        )
        encoder.model.load_state_dict(state["model_state"])
        encoder.model.eval()
        encoder.node_embeddings = state["node_embeddings"].cpu()
        encoder.relation_embeddings = state["relation_embeddings"].cpu()
        return encoder

    def _message_graph(self, triples: Tensor) -> tuple[Tensor, Tensor]:
        relation_count = len(self.relation_to_id)
        source = torch.cat((triples[:, 0], triples[:, 2]))
        destination = torch.cat((triples[:, 2], triples[:, 0]))
        edge_type = torch.cat((triples[:, 1], triples[:, 1] + relation_count))
        return torch.stack((source, destination)), edge_type

    def _sample_positive(self, triples: Tensor, epoch: int) -> Tensor:
        limit = self.config.max_edges_per_epoch
        if limit is None or len(triples) <= limit:
            return triples
        generator = torch.Generator(device="cpu")
        generator.manual_seed(self.config.seed + epoch)
        indexes = torch.randperm(len(triples), generator=generator)[:limit].to(triples.device)
        return triples[indexes]

    def _negative_sample(self, positive: Tensor, node_count: int) -> Tensor:
        count = max(self.config.negative_samples_per_positive, 1)
        negative = positive.repeat_interleave(count, dim=0).clone()
        replacements = torch.randint(0, node_count, (len(negative),), device=positive.device)
        corrupt_subject = torch.rand(len(negative), device=positive.device) < 0.5
        negative[corrupt_subject, 0] = replacements[corrupt_subject]
        negative[~corrupt_subject, 2] = replacements[~corrupt_subject]
        return negative

    @staticmethod
    def _resolve_device(value: str) -> torch.device:
        if value == "auto":
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")
        if value == "cuda" and not torch.cuda.is_available():
            raise ProviderConfigurationError("CUDA was requested for R-GCN training but is unavailable")
        return torch.device(value)

    @staticmethod
    def _set_seed(seed: int) -> None:
        random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    return vector if not norm else [value / norm for value in vector]
