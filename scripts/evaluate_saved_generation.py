"""Controlled LLM evaluation on saved rendered contexts; no retrieval rerun."""

from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.helpers.qa_prompt import evidence_qa_prompt, QA_PROMPT_VERSION
from src.adapters.datasets import get_dataset_adapter
from src.adapters.datasets.sampling import stratified_sample
from src.adapters.llm import OllamaLLM, OllamaLLMConfig
from src.evaluation.core import RetrievalRecord, evaluate_record, summarize_metrics
from src.evaluation.runner import write_evaluation_report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--questions", type=int, default=20)
    parser.add_argument(
        "--system", help="Required when the input report contains both systems"
    )
    parser.add_argument("--model", default="qwen3:4b-instruct")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--answer-cardinality", choices=["auto", "set"], default=None)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    folder = Path(args.input)
    all_records = list(
        map(json.loads, (folder / "retrieval_records.jsonl").open(encoding="utf8"))
    )
    systems = {r["system"] for r in all_records}
    system = args.system or (next(iter(systems)) if len(systems) == 1 else None)
    if system not in systems:
        parser.error("Select a system present in the input report using --system")
    saved = {r["sample_id"]: r for r in all_records if r["system"] == system}
    with (folder / "query_metrics.csv").open(encoding="utf8", newline="") as handle:
        metrics = [r for r in csv.DictReader(handle) if r["system"] == system]
    selected = stratified_sample(
        metrics, args.questions, key=lambda row: row.get("question_type", "")
    )
    source_config = json.loads((folder / "run_config.json").read_text(encoding="utf8"))
    dataset_config = source_config.get("dataset_config", {})
    if not dataset_config.get("adapter_name"):
        parser.error("Input report must record its dataset adapter and split")
    config_key = "normal_config" if system == "normal_grag" else "optimized_config"
    answer_cardinality = (
        args.answer_cardinality
        or source_config.get("answer_cardinality")
        or dataset_config.get(config_key, {}).get("answer_cardinality", "auto")
    )
    bundle = get_dataset_adapter(
        dataset_config["adapter_name"], **dataset_config.get("adapter_kwargs", {})
    ).load(
        limit_documents=dataset_config.get("limit_documents"), limit_eval_samples=None
    )
    samples = {sample.id: sample for sample in bundle.eval_samples}
    for row in selected:
        sample = samples.get(row["sample_id"])
        if (
            sample is None
            or sample.question != row["question"]
            or sample.answers != json.loads(row["answers"])
        ):
            raise ValueError(
                "Saved question/answers no longer match the configured dataset"
            )
    llm = OllamaLLM(
        OllamaLLMConfig(
            model=args.model,
            base_url=args.ollama_url,
            temperature=0,
            num_predict=512,
            keep_alive="5m",
            timeout_seconds=180,
            default_options={"num_gpu": 999, "num_ctx": 8192},
        )
    )
    records, rows = [], []
    for row in selected:
        record = RetrievalRecord.from_dict(saved[row["sample_id"]])
        sample = samples[row["sample_id"]]
        prompt = evidence_qa_prompt(
            record.question, record.context_text, answer_cardinality=answer_cardinality
        )
        start = time.perf_counter()
        response = llm.generate(
            prompt, system_prompt="Answer using only the supplied evidence."
        )
        generation_seconds = time.perf_counter() - start
        record.generated_answer = response.text
        record.system = "qwen_saved_context"
        record.details.update(
            generation_attempted=True,
            original_retrieval_seconds=record.latency_seconds,
            generation_seconds=generation_seconds,
            llm_usage=response.usage,
        )
        record.latency_seconds = generation_seconds
        records.append(record)
        rows.append(evaluate_record(sample, record))
        print(
            json.dumps(
                {
                    "completed": len(rows),
                    "sample": sample.id,
                    "generation_seconds": generation_seconds,
                    "exact_match": rows[-1]["exact_match"],
                    "f1": rows[-1].get("answer_set_f1", rows[-1]["token_f1"]),
                }
            ),
            flush=True,
        )
        write_evaluation_report(
            Path(args.output),
            records=records,
            rows=rows,
            run_config={
                "input": str(folder),
                "source_system": system,
                "dataset_config": dataset_config,
                "model": args.model,
                "answer_prompt_version": QA_PROMPT_VERSION,
                "answer_cardinality": answer_cardinality,
                "ollama_url": llm.config.base_url,
                "questions_requested": args.questions,
                "questions_completed": len(rows),
                "latency_protocol": "LLM generation on saved contexts only; retrieval excluded; first call includes cold model load",
                "protocol": "stratified subset of saved contexts; identical prompt/decoding for compared systems; gold labels used only for scoring",
            },
        )
    print(json.dumps(summarize_metrics(rows)), flush=True)


if __name__ == "__main__":
    main()
