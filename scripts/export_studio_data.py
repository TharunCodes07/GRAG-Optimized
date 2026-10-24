"""Export a small, provenance-preserving MetaQA replay for the local UI.

Run from the repository root. Does not copy question gold answers.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.optimized_grag.models.relation_plan import RelationPlanModel
from src.web.presentation import present_record


def export() -> None:
    planner = RelationPlanModel(ROOT / "artifacts/models/relation_plan_v6.npz")
    questions, benchmarks = [], []
    for hop, folder in [(1, "test/metaqa_1hop_vanilla_test"), (2, "comparison/metaqa_2hop_vanilla_test"), (3, "comparison/metaqa_3hop_vanilla_test")]:
        directory = ROOT / "reports/corrected_v6" / folder
        records = [json.loads(line) for line in (directory / "retrieval_records.jsonl").read_text(encoding="utf-8").splitlines() if line]
        summary = json.loads((directory / "summary_metrics.json").read_text(encoding="utf-8"))["systems"]
        run = json.loads((directory / "run_config.json").read_text(encoding="utf-8"))
        native_directory = ROOT / "reports/corrected_v6/native_final/test/betweenness_coverage/planned/1hop"
        if hop == 1 and "optimized_grag" not in summary:
            native_records = [json.loads(line) for line in (native_directory / "retrieval_records.jsonl").read_text(encoding="utf-8").splitlines() if line]
            for row in native_records:
                row["system"] = "optimized_grag"
                records.append(row)
            summary["optimized_grag"] = json.loads((native_directory / "summary_metrics.json").read_text(encoding="utf-8"))["systems"]["planned"]
        paired = {}
        by_system = {}
        for row in records:
            paired.setdefault(row["sample_id"], {})[row["system"]] = row
            by_system.setdefault(row["system"], []).append(row)
        candidates = []
        for sample_id, pair in paired.items():
            if set(pair) != {"normal_grag", "optimized_grag"}:
                continue
            optimized = present_record(pair["optimized_grag"], planner=planner)
            if not optimized["answers"] or not 3 <= len(optimized["graph"]["nodes"]) <= 20:
                continue
            score = abs(len(optimized["graph"]["nodes"]) - 9) + max(0, len(optimized["answers"]) - 5) * 3
            candidates.append((score, sample_id, pair, optimized))
        for _, sample_id, pair, optimized in sorted(candidates, key=lambda item: item[:2])[:6]:
            normal = present_record(pair["normal_grag"])
            normal["source_file"] = str((directory / "retrieval_records.jsonl").relative_to(ROOT)).replace("\\", "/")
            optimized["source_file"] = str(((native_directory if hop == 1 else directory) / "retrieval_records.jsonl").relative_to(ROOT)).replace("\\", "/")
            questions.append({
                "id": sample_id, "question": pair["optimized_grag"]["question"], "hop": hop,
                "source": "saved", "source_file": str((directory / "retrieval_records.jsonl").relative_to(ROOT)).replace("\\", "/"),
                "protocol": run.get("latency_protocol", "Retrieval latency; indexing excluded"),
                "paired_protocol": hop != 1,
                "results": {"normal_grag": normal, "optimized_grag": optimized},
            })
        for system, metrics in summary.items():
            rows = by_system[system]
            series_directory = native_directory if hop == 1 and system == "optimized_grag" else directory
            series_run = json.loads((series_directory / "run_config.json").read_text(encoding="utf-8"))
            stages = sorted({key.split(".")[-1] for row in rows for key in row.get("details", {}).get("stage_ms", {})})
            benchmarks.append({
                "hop": hop, "system": system, "queries": metrics["queries"],
                "mean_ms": metrics["latency_seconds"] * 1000,
                "p50_ms": metrics.get("latency_p50_seconds", 0) * 1000,
                "p95_ms": metrics.get("latency_p95_seconds", 0) * 1000,
                "context_recall": metrics.get("context_answer_set_recall"),
                "support_recall": metrics.get("supported_answer_recall"),
                "context_chars": metrics.get("mean_context_chars"),
                "evidence_count": metrics.get("mean_retrieved_units"),
                "stage_ms": {stage: mean(sum(value for name, value in row.get("details", {}).get("stage_ms", {}).items() if name.split(".")[-1] == stage) for row in rows) for stage in stages},
                "latencies": [row["latency_seconds"] * 1000 for row in rows],
                "source_file": str((series_directory / "summary_metrics.json").relative_to(ROOT)).replace("\\", "/"),
                "protocol": series_run.get("latency_protocol"),
                "paired_protocol": hop != 1,
            })
    payload = {
        "name": "MetaQA", "version": "schema-6",
        "description": "Local movie knowledge graph · vanilla test split",
        "provenance": "Measured retrieval experiments from this repository. Replay answers execute the trained directed relation plan on saved retrieved facts; reconstruction is outside recorded latency. No gold answers are used. CPU time, memory, energy and FLOPs were not recorded in these experiments.",
        "questions": questions, "benchmarks": benchmarks,
    }
    target = ROOT / "frontend/src/data/studio.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Exported {len(questions)} replay questions and {len(benchmarks)} benchmark series to {target}")


if __name__ == "__main__":
    export()
