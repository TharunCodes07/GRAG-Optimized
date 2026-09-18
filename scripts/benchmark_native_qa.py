"""CPU native-KB QA and capsule ablations; no gold annotations enter retrieval."""

from __future__ import annotations
import argparse
from collections import Counter
from dataclasses import replace, asdict
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_grag_evaluation import DATASETS
from src.adapters.datasets import get_dataset_adapter
from src.adapters.embedding import EmbeddingAdapter
from src.adapters.storage.graph_store import InMemoryGraphStore
from src.adapters.storage.vector_store import InMemoryVectorStore
from src.optimized_grag import OptimizedGraphRAG
from src.evaluation.core import evaluate_record, summarize_metrics, fingerprint_bundle
from scripts.run_grag_evaluation import _source_fingerprint, _file_fingerprint
from src.evaluation.runner import retrieval_record_from_output, write_evaluation_report


class NoEmbedding(EmbeddingAdapter):
    def embed_texts(self, texts):
        raise AssertionError(
            "Native exact-entity benchmark must not call an embedding model"
        )


class NoLLM:
    def generate(self, *args, **kwargs):
        raise AssertionError(
            "This benchmark uses learned plan execution, not LLM generation"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--questions", type=int, default=200)
    parser.add_argument(
        "--anchor-strategy",
        choices=["degree", "betweenness_coverage"],
        default="betweenness_coverage",
    )
    parser.add_argument(
        "--modes",
        nargs="+",
        choices=["planned", "capsule_only", "generic"],
        default=["planned", "capsule_only", "generic"],
    )
    parser.add_argument("--output-root", default="reports/corrected_v6/native")
    args = parser.parse_args()
    config = replace(
        DATASETS["metaqa_1hop"]["optimized_config"],
        answer_mode="symbolic",
        anchor_strategy=args.anchor_strategy,
    )
    bundles = [
        get_dataset_adapter("metaqa", hop=f"{hop}-hop", split=args.split).load(
            limit_eval_samples=args.questions
        )
        for hop in (1, 2, 3)
    ]
    pipeline = OptimizedGraphRAG(
        graph_store=InMemoryGraphStore(),
        vector_store=InMemoryVectorStore(),
        embedding_adapter=NoEmbedding(),
        llm=NoLLM(),
        config=config,
    )
    start = time.perf_counter()
    index_report = pipeline.index_dataset_bundle(bundles[0], include_documents=False)
    build_seconds = time.perf_counter() - start
    planner = pipeline.relation_planner
    if planner is None:
        raise RuntimeError("Train the relation planner before this benchmark")
    for mode in args.modes:
        pipeline.relation_planner = None if mode == "generic" else planner
        pipeline.config.retrieval_scope = (
            "capsules" if mode == "capsule_only" else "capsules_with_portals"
        )
        for hop, bundle in enumerate(bundles, 1):
            records, rows = [], []
            for sample in bundle.eval_samples:
                start = time.perf_counter()
                output = (
                    pipeline.answer(sample.question)
                    if mode != "generic"
                    else pipeline.retrieve(sample.question)
                )
                latency = time.perf_counter() - start
                record = retrieval_record_from_output(
                    system=mode, sample=sample, output=output, latency_seconds=latency
                )
                records.append(record)
                rows.append(evaluate_record(sample, record))
            folder = (
                Path(args.output_root)
                / args.split
                / args.anchor_strategy
                / mode
                / f"{hop}hop"
            )
            write_evaluation_report(
                folder,
                records=records,
                rows=rows,
                run_config={
                    "source_fingerprint": _source_fingerprint(),
                    "bundle_fingerprint": fingerprint_bundle(
                        bundle, bundle.eval_samples
                    ),
                    "model_fingerprint": _file_fingerprint(
                        [
                            Path(config.relation_plan_artifact).with_suffix(s)
                            for s in [".npz", ".json"]
                        ]
                    ),
                    "split": args.split,
                    "hop": hop,
                    "sampling": "proportional complete-split question-type stratification",
                    "config": asdict(config),
                    "capsule_build_seconds": build_seconds,
                    "index": asdict(index_report),
                    "mode_counts": dict(
                        Counter(r.details.get("path_search_mode") for r in records)
                    ),
                    "latency_protocol": "CPU query processing including relation prediction and context construction; offline indexing excluded; no embedding or LLM calls",
                    "qa_protocol": "predicted directed relation plan executed on indexed KB; endpoints of rendered witness paths only; generic mode is retrieval only",
                    "capsule_attribution": "planned traversal uses all KB facts including portals; capsule_only forbids every edge outside selected capsules",
                },
            )
            print(
                json.dumps(
                    {
                        "mode": mode,
                        "hop": hop,
                        "summary": summarize_metrics(rows),
                        "folder": str(folder),
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
