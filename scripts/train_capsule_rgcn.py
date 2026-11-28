"""Rebuild custom capsules and train/export a leakage-safe R-GCN artifact."""

from __future__ import annotations
import argparse
import json
import sys
import time
from pathlib import Path
import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.adapters.datasets import get_dataset_adapter
from src.optimized_grag.config import OptimizedGraphRAGConfig
from src.optimized_grag.graph import LocalGraph
from src.optimized_grag.graph_construction import build_training_graph
from src.optimized_grag.partitioning import CapsuleConstructionPipeline
from src.optimized_grag.models import capsule_fingerprint
from src.optimized_grag.models.rgcn import (
    CapsuleRGCN,
    split_edges,
    build_message_tensors,
)
from src.optimized_grag.models.training import (
    FilteredTailSampler,
    graph_loss,
    sampled_tail_metrics,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset", choices=["metaqa", "multihop_rag", "2wiki"], default="metaqa"
    )
    # One epoch is one full-batch optimiser step; 30 steps left the randomly
    # initialised node embeddings essentially untrained (best epoch == last).
    parser.add_argument("--epochs", type=int, default=400)
    parser.add_argument(
        "--negative-refresh",
        type=int,
        default=5,
        help="Resample training negatives every N epochs (sampling is CPU-bound).",
    )
    parser.add_argument("--output", default=None)
    parser.add_argument(
        "--anchor-strategy",
        choices=["degree", "betweenness_coverage"],
        default="betweenness_coverage",
    )
    parser.add_argument("--betweenness-samples", type=int, default=16)
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error("--epochs must be positive")
    torch.manual_seed(42)
    np.random.seed(42)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True, warn_only=True)
    options = {
        "adapter_name": args.dataset,
        "adapter_kwargs": {"split": "train"},
        "graph_from_documents": args.dataset != "metaqa",
        "limit_documents": None if args.dataset == "metaqa" else 800,
        "chunk_size": 900,
        "chunk_overlap": 120,
    }
    bundle = get_dataset_adapter(args.dataset, **options["adapter_kwargs"]).load(
        limit_documents=options["limit_documents"], limit_eval_samples=1
    )
    if args.dataset == "metaqa":
        # Exactly the runtime native graph (OptimizedGraphRAG.index_dataset_bundle
        # with include_documents=False) and the runtime MetaQA capsule config,
        # so the exported capsule fingerprint can bind at query time.
        from dataclasses import replace

        from scripts.run_grag_evaluation import DATASETS

        graph = LocalGraph()
        graph.add_nodes(list(bundle.graph_nodes))
        graph.add_edges(list(bundle.graph_edges))
        graph_report = {
            "source": "native_kb",
            "nodes": len(graph.nodes),
            "edges": len(graph.edges),
        }
        config = replace(
            DATASETS["metaqa_1hop"]["optimized_config"],
            anchor_strategy=args.anchor_strategy,
            betweenness_samples=args.betweenness_samples,
        )
    else:
        graph, graph_report = build_training_graph(bundle, options)
        config = OptimizedGraphRAGConfig(
            max_capsule_nodes=250,
            max_capsule_edges=900,
            anchor_strategy=args.anchor_strategy,
            betweenness_samples=args.betweenness_samples,
        )
    options["capsule_config"] = {
        k: getattr(config, k)
        for k in [
            "max_capsule_nodes",
            "max_capsule_edges",
            "max_region_nodes",
            "max_hops",
            "anchor_strategy",
            "betweenness_samples",
        ]
    }
    start = time.perf_counter()
    capsules = CapsuleConstructionPipeline(config=config).build(graph)
    print(
        json.dumps(
            {"capsule_build_seconds": time.perf_counter() - start, **capsules.metadata}
        ),
        flush=True,
    )
    node_ids = sorted(graph.nodes)
    node_index = {n: i for i, n in enumerate(node_ids)}
    relations = sorted({e.type for e in graph.edges.values()})
    relation_index = {r: i for i, r in enumerate(relations)}
    triples = [
        (node_index[e.source_id], node_index[e.target_id], relation_index[e.type])
        for e in graph.edges.values()
    ]
    train, val = split_edges(triples)
    assert not set(train) & set(val)
    sampler = FilteredTailSampler(triples, len(node_ids))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    message_index, message_type = build_message_tensors(
        train, num_relations=len(relations), device=device
    )
    model = CapsuleRGCN(len(node_ids), len(relations), dim=64, layers=2).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.002, weight_decay=0.0001)
    train_rows = torch.tensor(train, device=device)
    val_rows = torch.tensor(val, device=device)
    val_neg = torch.tensor(sampler.training_targets(val, 43), device=device)
    history = []
    best = float("inf")
    best_state = None
    negatives = None
    for epoch in range(1, args.epochs + 1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        embeddings = model.encode(message_index, message_type)
        if negatives is None or (epoch - 1) % max(1, args.negative_refresh) == 0:
            negatives = torch.tensor(
                sampler.training_targets(train, 42 + epoch), device=device
            )
        loss = graph_loss(model, embeddings, train_rows, negatives)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1)
        optimizer.step()
        model.eval()
        with torch.no_grad():
            embeddings = model.encode(message_index, message_type)
            val_loss = float(graph_loss(model, embeddings, val_rows, val_neg))
        row = {"epoch": epoch, "train_loss": float(loss.detach()), "val_loss": val_loss}
        history.append(row)
        if epoch == 1 or epoch % 20 == 0 or epoch == args.epochs:
            print(json.dumps(row), flush=True)
        if val_loss < best:
            best = val_loss
            best_state = {
                k: v.detach().cpu().clone() for k, v in model.state_dict().items()
            }
    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        embeddings = model.encode(message_index, message_type)
        metrics = sampled_tail_metrics(model, embeddings, val, sampler)
    node_vectors = embeddings.cpu().numpy()
    vectors = []
    for capsule in capsules.capsules:
        vector = node_vectors[[node_index[n] for n in sorted(capsule.node_ids)]].mean(
            axis=0
        )
        vectors.append(vector / max(float(np.linalg.norm(vector)), 1e-12))
    output = Path(args.output or f"artifacts/rgcn/{args.dataset}_corrected_v7")
    output.mkdir(parents=True, exist_ok=True)
    edges = sorted(graph.edges.values(), key=lambda e: e.id)
    np.savez_compressed(
        output / "capsule_rgcn_embeddings_v4.npz",
        capsule_ids=np.asarray([c.id for c in capsules.capsules]),
        embeddings=np.asarray(vectors),
        search_texts=np.asarray([c.summary for c in capsules.capsules], dtype=object),
        capsule_node_ids=np.asarray(
            [sorted(c.node_ids) for c in capsules.capsules], dtype=object
        ),
        capsule_edge_ids=np.asarray(
            [sorted(c.edge_ids) for c in capsules.capsules], dtype=object
        ),
        graph_edge_ids=np.asarray([e.id for e in edges], dtype=object),
        graph_edge_sources=np.asarray([e.source_id for e in edges], dtype=object),
        graph_edge_targets=np.asarray([e.target_id for e in edges], dtype=object),
        graph_edge_types=np.asarray([e.type for e in edges], dtype=object),
    )
    torch.save(best_state, output / "capsule_rgcn.pt")
    metadata = {
        "training_schema_version": 7,
        "dataset": options,
        "node_ids": node_ids,
        "relation_types": relations,
        "capsule_fingerprint": capsule_fingerprint(capsules.capsules),
        "projection_manifest": "capsule_rgcn_embeddings_v4.npz:search_texts+membership+graph_edges",
        "seed": 42,
        "best_val_loss": best,
        "best_epoch": min(history, key=lambda row: row["val_loss"])["epoch"],
        "history": history,
        "validation_metrics": metrics,
        "graph_report": graph_report,
        "capsule_metadata": capsules.metadata,
        "unique_train_triples": len(train),
        "unique_validation_triples": len(val),
        "duplicate_split_overlap": 0,
        "ranking_protocol": "fixed unique filtered sampled tails; up to 99 negatives; average tie rank",
        "decoder": "DistMult; symmetric, relation-aware link reconstruction; not QA accuracy",
        "runtime_role": "optional structural ablation; fast native retrieval uses the separate directed relation planner",
    }
    (output / "capsule_rgcn_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf8"
    )
    print(json.dumps({"artifact": str(output), "validation": metrics}), flush=True)


if __name__ == "__main__":
    main()
