"""Lazy, serialized access to the existing MetaQA pipelines.

Index construction happens in a job, not during ASGI startup. All live pipeline
mutation is confined to one worker because the instrumentation is stateful.
"""
from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
import json
import logging
import os
import re
from pathlib import Path
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = ROOT / "frontend/src/data/studio.json"
log = logging.getLogger(__name__)


class StudioService:
    def __init__(self, catalog_path: Path = CATALOG_PATH):
        self.catalog_path = catalog_path
        self.jobs: OrderedDict[str, dict] = OrderedDict()
        self.lock = threading.Lock()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="metaqa")
        self.bundle = None
        self.pipelines = {}
        self.index_seconds = {}
        self.cancellations: dict[str, threading.Event] = {}

    def catalog(self) -> dict:
        return json.loads(self.catalog_path.read_text(encoding="utf-8"))

    def health(self) -> dict:
        with self.lock:
            active = sum(job["status"] in {"queued", "running"} for job in self.jobs.values())
            ready = list(self.pipelines)
        return {"status": "ok", "dataset": "MetaQA", "ready_systems": ready,
                "active_jobs": active, "embedding_model": os.getenv("METAQA_EMBEDDING_MODEL", "nomic-embed-text"),
                "llm_model": os.getenv("METAQA_LLM_MODEL", "qwen3:4b-instruct"),
                "note": "Chat uses the selected Ollama, Groq, or Gemini model. Baseline retrieval uses a separate local embedding server."}

    def submit(self, request) -> dict:
        # Never retain credentials in job state, logs, or the polling response.
        secret = request.api_key.get_secret_value() if request.api_key else None
        payload = request.model_dump(exclude={"api_key"})
        with self.lock:
            if sum(job["status"] in {"queued", "running"} for job in self.jobs.values()) >= 4:
                raise OverflowError("The local worker is busy. Wait for a run to finish.")
            for key in list(self.jobs):
                if len(self.jobs) < 40:
                    break
                if self.jobs[key]["status"] in {"complete", "failed", "cancelled"}:
                    del self.jobs[key]
                    self.cancellations.pop(key, None)
            job_id = uuid.uuid4().hex
            job = {"id": job_id, "status": "queued", "phase": "Waiting for the local worker", "progress": 0,
                   "created_at": datetime.now(timezone.utc).isoformat(), "request": payload,
                   "results": {}, "drafts": {}, "system_status": {}, "errors": {}, "source": "live",
                   "retrieval_question": payload["question"], "preparation_ms": 0}
            self.jobs[job_id] = job
            self.cancellations[job_id] = threading.Event()
        self.executor.submit(self._run, job_id, payload, secret)
        return self.get_job(job_id)

    def cancel(self, job_id: str) -> dict:
        with self.lock:
            if job_id not in self.jobs:
                raise KeyError(job_id)
            if self.jobs[job_id]["status"] in {"queued", "running"}:
                self.cancellations[job_id].set()
                self.jobs[job_id].update(status="cancelled", phase="Run cancelled")
        return self.get_job(job_id)

    def get_job(self, job_id: str) -> dict:
        with self.lock:
            if job_id not in self.jobs:
                raise KeyError(job_id)
            return deepcopy(self.jobs[job_id])

    def _update(self, job_id: str, **values) -> None:
        with self.lock:
            self.jobs[job_id].update(values)

    def _load_bundle(self):
        if self.bundle is None:
            from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig
            self.bundle = MetaQADatasetAdapter(MetaQADatasetConfig(
                root=Path(os.getenv("METAQA_DATA_ROOT", str(ROOT / "data/datasets/metaqa"))),
                split="test",
            )).load(limit_eval_samples=1)
        return self.bundle

    def _pipeline(self, system: str):
        if system in self.pipelines:
            return self.pipelines[system]
        from scripts.run_grag_evaluation import DATASETS
        from src.adapters.embedding import (
            CachingEmbeddingAdapter, OllamaEmbeddingAdapter, OllamaEmbeddingConfig,
            LlamaCppEmbeddingAdapter, LlamaCppEmbeddingConfig, local_embedding_cache_namespace,
        )
        from src.adapters.llm import OllamaLLM, OllamaLLMConfig
        from src.adapters.storage.graph_store import InMemoryGraphStore
        from src.adapters.storage.vector_store import InMemoryVectorStore, NumpyVectorStore
        from src.compute_eval import InMemoryComputeTracker
        from src.evaluation import fingerprint_bundle, fingerprint_run
        from src.g_rag import GraphRAG
        from src.optimized_grag import OptimizedGraphRAG

        bundle = self._load_bundle()
        dataset = DATASETS["metaqa_3hop"]
        model = os.getenv("METAQA_EMBEDDING_MODEL", "nomic-embed-text")
        base = (LlamaCppEmbeddingAdapter(LlamaCppEmbeddingConfig(
            model=model, base_url=os.getenv("METAQA_EMBEDDING_URL", "http://127.0.0.1:11435"), timeout_seconds=30,
        )) if os.getenv("METAQA_EMBEDDING_BACKEND", "ollama") == "llama_cpp" else OllamaEmbeddingAdapter(OllamaEmbeddingConfig(
            model=model, base_url=os.getenv("METAQA_EMBEDDING_URL", "http://127.0.0.1:11434"), timeout_seconds=30,
        )))
        namespace = local_embedding_cache_namespace(model)
        embedding = CachingEmbeddingAdapter(base, cache_path=ROOT / "artifacts/cache/embeddings.sqlite3",
                                            namespace=namespace, model_name=model, cache_queries=False)
        llm = OllamaLLM(OllamaLLMConfig(model=os.getenv("METAQA_LLM_MODEL", "qwen3:4b-instruct"),
                                       base_url=os.getenv("METAQA_OLLAMA_URL", "http://127.0.0.1:11434"), timeout_seconds=120))
        tracker = InMemoryComputeTracker(log_stages=False)
        started = time.perf_counter()
        if system == "optimized_grag":
            config = replace(dataset["optimized_config"],
                             relation_plan_artifact=str(ROOT / "artifacts/models/relation_plan_v6.npz"), answer_mode="symbolic")
            pipeline = OptimizedGraphRAG(graph_store=InMemoryGraphStore(), vector_store=InMemoryVectorStore(),
                                         embedding_adapter=embedding, llm=llm, config=config, instrumentation=tracker)
            if pipeline.relation_planner is None:
                raise RuntimeError("Relation planner not found. Run python scripts/train_relation_plan.py first.")
            pipeline.index_dataset_bundle(bundle, include_documents=False)
        else:
            # Verify the embedding server BEFORE an expensive first index build.
            base.embed_query("MetaQA studio readiness check")
            config = replace(dataset["normal_config"])
            fingerprint = fingerprint_run({"corpus": fingerprint_bundle(bundle, []), "embedding_namespace": namespace,
                                           "chunk_size": config.chunk_size, "chunk_overlap": config.chunk_overlap,
                                           "store": "numpy_exact_cosine_v1"})
            cache_dir = Path(os.getenv("METAQA_VECTOR_INDEX", str(ROOT / "artifacts/cache/vector_indexes" / fingerprint)))
            pipeline = GraphRAG(graph_store=InMemoryGraphStore(), vector_store=NumpyVectorStore(cache_directory=cache_dir),
                                embedding_adapter=embedding, llm=llm, config=config, instrumentation=tracker)
            pipeline.index_dataset_bundle(bundle, include_documents=True)
        with self.lock:
            self.pipelines[system] = pipeline
            self.index_seconds[system] = time.perf_counter() - started
        return pipeline

    def _run(self, job_id: str, payload: dict, secret: str | None = None) -> None:
        from src.adapters.datasets.base import EvaluationSample
        from src.evaluation.runner import retrieval_record_from_output
        from src.web.presentation import present_record
        from src.web.presentation import expand_capsule_graph
        from src.web.providers import ChatProvider, ProviderError
        from src.web.prompts import ANSWER_PROMPT_VERSION, answer_messages, generation_facts

        cancelled = self.cancellations[job_id].is_set
        if cancelled():
            return
        generator = None
        retrieval_question = payload["question"]
        try:
            if payload["generate"]:
                model = payload["model"] or (os.getenv("METAQA_LLM_MODEL", "qwen3:4b-instruct") if payload["provider"] == "ollama" else "")
                generator = ChatProvider(payload["provider"], model, secret)
                # A shared standalone query gives both retrievers identical input.
                # The user's hop/type labels and benchmark gold answers are absent.
                if not re.search(r"\[[^\]]+\]", retrieval_question):
                    self._update(job_id, status="running", phase="Resolving the question and movie entity", progress=3)
                    prepare_started = time.perf_counter()
                    rewritten = generator.chat([
                        {"role": "system", "content": "Rewrite the latest message as one standalone movie knowledge-graph question. Resolve pronouns from the conversation. Put each explicit seed movie, actor, or director name in [square brackets]. Preserve the user's meaning. Return only the question, no answer or commentary. If the question is already standalone, only add brackets to its seed entity. Do not invent an entity."},
                        *payload["history"], {"role": "user", "content": retrieval_question},
                    ], max_tokens=220, cancelled=cancelled)
                    retrieval_question = rewritten.text.strip().strip('"')
                    if not 3 <= len(retrieval_question) <= 1200:
                        raise ProviderError("The model could not resolve a standalone question. Try including the entity in [brackets].")
                    self._update(job_id, retrieval_question=retrieval_question, preparation_ms=(time.perf_counter() - prepare_started) * 1000)
        except Exception as exc:
            self._update(job_id, status="failed", phase="Model connection failed", errors={"model": str(exc) if isinstance(exc, ProviderError) else "Could not prepare the model request."}, progress=100)
            return

        self._update(job_id, status="running", phase="Loading the MetaQA knowledge graph", progress=5)
        systems = ["optimized_grag"] if payload["mode"] == "demo" else ["optimized_grag", "normal_grag"]
        results, errors, drafts, states = {}, {}, {}, {}
        for index, system in enumerate(systems):
            if cancelled():
                return
            try:
                label = "capsule graph" if system == "optimized_grag" else "GraphRAG vector index"
                states[system] = "indexing"
                self._update(job_id, phase=f"Preparing {label} · first build can take a few minutes", progress=10 + index * 40, system_status=dict(states))
                pipeline = self._pipeline(system)
                if system == "optimized_grag":
                    pipeline.config.answer_mode = "symbolic"
                    pipeline.config.retrieval_scope = payload["scope"]
                pipeline.instrumentation.metrics.clear()
                pipeline.instrumentation.counts.clear()
                pipeline.instrumentation.values.clear()
                if cancelled():
                    return
                states[system] = "retrieving"
                self._update(job_id, phase=f"Retrieving with {'optimized GraphRAG' if system == 'optimized_grag' else 'GraphRAG'}", progress=25 + index * 40, system_status=dict(states))
                started, cpu_started = time.perf_counter(), time.process_time()
                output = pipeline.retrieve(retrieval_question) if payload["generate"] or system == "normal_grag" else pipeline.answer(retrieval_question)
                elapsed, cpu_ms = time.perf_counter() - started, (time.process_time() - cpu_started) * 1000
                # No benchmark gold labels enter a user query.
                sample = EvaluationSample(id=job_id, question=retrieval_question, answers=[], metadata={"dataset": "MetaQA"})
                record = retrieval_record_from_output(system=system, sample=sample, output=output, latency_seconds=elapsed).to_dict()
                record["details"]["cpu_ms"] = cpu_ms
                record["details"]["llm_calls"] = int(payload["generate"])
                result = present_record(record, saved=False)
                result["index_seconds"] = self.index_seconds.get(system, 0)
                result["retrieval_ms"] = elapsed * 1000
                result["generation_ms"] = 0
                context = getattr(output, "context", output)
                if system == "optimized_grag":
                    result["graph"] = expand_capsule_graph(result["graph"], context)
                if generator:
                    facts = generation_facts(record)
                    result.update(answer="", answer_origin=f"{payload['provider'].title()} · {generator.model}", provider=payload["provider"], model=generator.model)
                    result["generation_context"] = facts
                    result["details"]["answer_prompt_version"] = ANSWER_PROMPT_VERSION
                    result["details"]["generation_context_chars"] = len(facts)
                    results[system] = result
                    drafts[system] = ""
                    states[system] = "generating"
                    self._update(job_id, results=deepcopy(results), system_status=dict(states), phase=f"{payload['provider'].title()} is answering · {'Optimized' if system == 'optimized_grag' else 'GraphRAG'}")
                    last_push = 0.0

                    def on_delta(text):
                        nonlocal last_push
                        drafts[system] += text
                        if time.perf_counter() - last_push > .06:
                            self._update(job_id, drafts=dict(drafts))
                            last_push = time.perf_counter()

                    generation_started, generation_cpu = time.perf_counter(), time.process_time()
                    response = generator.chat(answer_messages(payload["question"], retrieval_question, facts), on_delta=on_delta, cancelled=cancelled)
                    generation_ms = (time.perf_counter() - generation_started) * 1000
                    result.update(answer=response.text, generation_ms=generation_ms, latency_ms=elapsed * 1000 + generation_ms,
                                  first_token_ms=elapsed * 1000 + response.first_token_ms if response.first_token_ms is not None else None,
                                  usage=response.usage, cpu_ms=cpu_ms + (time.process_time() - generation_cpu) * 1000)
                    result["stage_ms"]["generate_answer"] = generation_ms
                result["protocol"] = "Sequential retrieval + selected-model generation; the same provider/model is used for both pipelines. Offline indexing and shared query rewriting are reported separately. Query embeddings are uncached. CPU time excludes external model-server compute."
                results[system] = result
                states[system] = "complete"
            except Exception as exc:
                if cancelled():
                    return
                log.exception("MetaQA %s run failed", system)
                errors[system] = str(exc) if isinstance(exc, ProviderError) else ("Baseline needs its embedding server and a compatible index. " if system == "normal_grag" else "Check the MetaQA data and planner. ") + str(exc)[:350]
                states[system] = "failed"
            self._update(job_id, results=deepcopy(results), drafts=dict(drafts), errors=dict(errors), system_status=dict(states))
        self._update(job_id, status="complete" if results else "failed", progress=100,
                     phase="Run complete" if not errors else "Run finished with a pipeline error")

    def close(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)
