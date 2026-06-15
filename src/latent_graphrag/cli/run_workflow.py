from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
from latent_graphrag.application.ingest_service import IngestService
from latent_graphrag.application.label_service import GoldSubgraphLabelService
from latent_graphrag.application.partition_service import PartitionService
from latent_graphrag.cli.common import load_yaml
from latent_graphrag.infra.provider_factory import build_default_factory
from latent_graphrag.infra.runtime import _partitioners_from_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local GraphRAG MVP workflow.")
    parser.add_argument("--workflow", default="configs/workflow_metaqa_mvp.yaml")
    parser.add_argument("--config", default="configs/experiments_metaqa_mvp.yaml")
    args = parser.parse_args(argv)

    config = load_yaml(args.config)
    _ = load_yaml(args.workflow)
    factory = build_default_factory()
    dataset = factory.create("dataset", config.get("dataset", {"provider": "fixture"}))
    graph_store = factory.create("graph_store", config.get("graph_store", {"provider": "networkx"}))
    artifact_store = LocalArtifactStore(config.get("artifacts", {}).get("store", {}).get("root", "artifacts"))

    ingest = IngestService(dataset, graph_store).ingest()
    subgraphs = PartitionService(
        _partitioners_from_config(config),
        dedupe=config.get("partitioning", {}).get("dedupe", True),
    ).partition(ingest.graph_snapshot)
    graph_store.save_subgraph_refs(subgraphs)

    label_cfg = config.get("labeling", {})
    records = GoldSubgraphLabelService(
        min_coverage=float(label_cfg.get("min_positive_coverage_classifier", 1.0)),
        compactness_alpha=float(label_cfg.get("compactness_alpha", 0.0)),
    ).build_records(
        ingest.questions,
        subgraphs,
        graph_store,
        max_hops=int(label_cfg.get("max_path_hops", 3)),
    )

    manifests = {
        "graph_snapshot": artifact_store.write_json(
            "graph_snapshot",
            dataset.name,
            {
                "id": ingest.graph_snapshot.id,
                "metadata": ingest.graph_snapshot.metadata,
                "triples": [triple.as_tuple() for triple in ingest.triples],
            },
        ),
        "subgraph_registry": artifact_store.write_json(
            "subgraph_registry",
            dataset.name,
            [asdict(ref) for ref in subgraphs],
        ),
        "router_records": artifact_store.write_json(
            "router_records",
            dataset.name,
            [asdict(record) for record in records],
        ),
    }
    print(json.dumps({name: manifest.to_dict() for name, manifest in manifests.items()}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
