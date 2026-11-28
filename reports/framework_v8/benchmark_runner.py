"""Sequential, planner-free framework evaluation with development-only selection.

The primary configuration is shared across all corpora. Dataset labels are used
only by adapters, output contracts, sampling and scoring. All measurements are
fresh; no query/answer cache. Ablations are explicitly separate from the primary.
"""
from __future__ import annotations
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "4"
import argparse
from collections import defaultdict
import copy
import ctypes
from contextlib import contextmanager
import psutil
from dataclasses import asdict, replace
from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import random
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from threadpoolctl import threadpool_limits, threadpool_info
from scripts.benchmark_matched_grag import BenchmarkEmbedding
from scripts.run_grag_evaluation import DATASETS, _source_fingerprint, _file_fingerprint
from src.adapters.datasets import get_dataset_adapter
from src.adapters.datasets.base import DatasetBundle
from src.adapters.datasets.sampling import stratified_sample
from src.adapters.embedding import OllamaEmbeddingAdapter, OllamaEmbeddingConfig, local_embedding_cache_namespace
from src.adapters.llm import OllamaLLM, OllamaLLMConfig
from src.adapters.storage.graph_store import InMemoryGraphStore
from src.compute_eval import InMemoryComputeTracker
from src.evaluation import evaluate_record, fingerprint_bundle, summarize_metrics
from src.evaluation.framework_metrics import QueryCPUCounter, WorkVectorStore, retention
from src.evaluation.runner import retrieval_record_from_output, write_evaluation_report
from src.g_rag import GraphRAG
from src.helpers.qa_prompt import evidence_qa_prompt, QA_PROMPT_VERSION
from src.optimized_grag import OptimizedGraphRAG
from src.optimized_grag.models import TrainedStructuralEncoder
from src.optimized_grag.models.relation_plan import RelationPlanModel
from src.optimized_grag.profiles import general_framework_config
from src.optimized_grag.retrieval import CapsuleIndex


@contextmanager
def prevent_sleep():
    # Process-local request only; no persistent power-plan change.
    if os.name == "nt":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        yield
    finally:
        if os.name == "nt":
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)


def awake_seconds():
    if os.name == "nt":
        ticks = ctypes.c_ulonglong()
        if ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(ticks)):
            return ticks.value / 10_000_000
    return time.perf_counter()


def emit(event, **values):
    print(json.dumps({"event": event, **values}), flush=True)


class MeasuredEmbedding(BenchmarkEmbedding):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.query_usage = []

    def embed_queries(self, texts):
        result = super().embed_queries(texts)
        self.query_usage.append(dict(result.usage))
        return result


def sample_key(sample):
    return str(sample.metadata.get("question_type") or sample.metadata.get("type") or "")


def prior_ids(group):
    folder = ROOT / "reports/matched_v7/retrieval" / group / "retrieval_records.jsonl"
    if not folder.exists():
        return set()
    with folder.open(encoding="utf8") as handle:
        return {json.loads(line)["sample_id"] for line in handle}


def load_inputs(dataset, args):
    development = args.phase == "dev"
    count = args.dev_questions if development else args.questions
    groups = {}
    if dataset == "metaqa":
        bundle = None
        for hop in (1, 2, 3):
            loaded = get_dataset_adapter("metaqa", hop=f"{hop}-hop", split="dev" if development else "test").load(limit_eval_samples=None)
            group = f"metaqa_{hop}hop"
            excluded = set() if development else prior_ids(group)
            candidates = [s for s in loaded.eval_samples if s.id not in excluded]
            selected = stratified_sample(candidates, count, key=sample_key, seed=2026)
            if len(selected) != count:
                raise RuntimeError(f"Insufficient fresh questions for {group}")
            groups[group] = selected
            if bundle is None:
                bundle = loaded
            else:
                assert [e.id for e in loaded.graph_edges] == [e.id for e in bundle.graph_edges]
        baseline_config = DATASETS["metaqa_1hop"]["normal_config"]
        contract = "set"
    elif dataset == "multihop_rag":
        bundle = get_dataset_adapter(dataset, split="dev" if development else "test").load(limit_documents=None, limit_eval_samples=None)
        excluded = set() if development else prior_ids(dataset)
        candidates = [s for s in bundle.eval_samples if s.id not in excluded]
        selected = stratified_sample(candidates, count, key=sample_key, seed=2026)
        if len(selected) != count:
            raise RuntimeError("Not enough MultiHop-RAG questions disjoint from v7")
        groups[dataset] = selected
        baseline_config = DATASETS[dataset]["normal_config"]
        contract = "auto"
    else:
        # Corpus rows are fixed independently of the evaluated question count.
        corpus_rows = args.wiki_dev_rows if development else args.wiki_rows
        bundle = get_dataset_adapter("2wiki", split="train" if development else "validation").load(
            limit_documents=corpus_rows, limit_eval_samples=None)
        selected = stratified_sample(bundle.eval_samples, count, key=sample_key, seed=2026)
        if len(selected) != count:
            raise RuntimeError("Not enough 2Wiki corpus rows for the requested questions")
        groups[dataset] = selected
        bundle.metadata["fixed_corpus_context_rows"] = corpus_rows
        bundle.metadata["scope"] = "deduplicated article pool from fixed context rows; not full Wikipedia"
        baseline_config = DATASETS["2wiki"]["normal_config"]
        contract = "auto"
    return bundle, groups, baseline_config, contract


def clone_pipeline(pipeline, *, config=None, semantics=True, rgcn=False, planner=False, embedding=None):
    view = copy.copy(pipeline)
    view.config = config or replace(pipeline.config)
    view.context_builder = copy.copy(pipeline.context_builder)
    view.context_builder.max_chars = view.config.max_context_chars
    view.context_builder.max_source_snippets = view.config.max_source_snippets
    view.context_builder.source_fusion_mode = view.config.source_fusion_mode
    view.path_searcher = copy.copy(pipeline.path_searcher)
    view.path_searcher.direct_seed_path_search = view.config.direct_seed_path_search
    view.path_searcher.seed_expansion_depth = view.config.seed_expansion_depth
    view.path_searcher.max_seed_expansion_nodes = view.config.max_seed_expansion_nodes
    view.router = copy.copy(pipeline.router)
    view.capsule_index = copy.copy(pipeline.capsule_index)
    view.relation_planner = None
    view.instrumentation = InMemoryComputeTracker(log_stages=False)
    if not semantics:
        view.config = replace(view.config, semantic_routing=False)
        view.capsule_index._retrieval_matrix = None
        view.capsule_index.retrieval_mode = "exact_entity_only"
        view._relation_matrix = None
    if rgcn:
        encoder = TrainedStructuralEncoder(ROOT / "artifacts/rgcn/metaqa_corrected_v7")
        capsules = pipeline.capsule_index.capsules()
        encoder.bind_capsules(capsules)
        if not encoder.structural_vectors_enabled:
            raise RuntimeError("R-GCN ablation cannot bind to the shared capsule build")
        view.structural_encoder = encoder
        index = CapsuleIndex(structural_encoder=encoder, weights=pipeline.capsule_index.weights,
            max_reserved_seed_capsules=view.config.max_reserved_seed_capsules,
            exact_seed_semantic_weight=view.config.exact_seed_semantic_weight)
        index.build(capsules=capsules, embedding_adapter=embedding,
                    supergraph=pipeline.capsule_index.supergraph, semantic_routing=True)
        view.capsule_index = index
        view.router.structural_encoder = encoder
    if planner:
        artifact = ROOT / "artifacts/models/relation_plan_v6.npz"
        view.relation_planner = RelationPlanModel(artifact)
        view.config = replace(view.config, relation_plan_artifact=str(artifact))
    view.router.capsule_index = view.capsule_index
    return view


def build_cases(dataset, args, embedding, llm, selected):
    bundle, groups, baseline_config, contract = load_inputs(dataset, args)
    corpus_hash = fingerprint_bundle(bundle, [])
    cache_payload = {"corpus": corpus_hash, "embedding": embedding.namespace,
                     "config": asdict(baseline_config), "source": _source_fingerprint()}
    cache_key = hashlib.sha256(json.dumps(cache_payload, sort_keys=True).encode()).hexdigest()
    baseline = GraphRAG(
        graph_store=InMemoryGraphStore(),
        vector_store=WorkVectorStore(cache_directory=ROOT / "artifacts/cache/framework_v8/indexes" / cache_key),
        embedding_adapter=embedding, llm=llm, config=baseline_config,
        instrumentation=InMemoryComputeTracker(log_stages=False))
    base_config = general_framework_config(context_chars=6000)
    base = OptimizedGraphRAG(graph_store=InMemoryGraphStore(), vector_store=WorkVectorStore(),
        embedding_adapter=embedding, llm=llm, config=base_config,
        instrumentation=InMemoryComputeTracker(log_stages=False))
    indexes = {}
    native = bool(bundle.graph_nodes and bundle.graph_edges)
    for name, pipeline in [("baseline", baseline), ("framework_index", base)]:
        started = time.perf_counter()
        fresh = embedding.fresh_vectors
        report = pipeline.index_dataset_bundle(bundle, include_documents=(name == "baseline" or not native))
        indexes[name] = {"seconds": time.perf_counter()-started, "report": asdict(report),
                         "nodes": len(pipeline.graph_store._nodes), "edges": len(pipeline.graph_store._edges),
                         "vectors": len(pipeline.vector_store._documents),
                         "fresh_embeddings": embedding.fresh_vectors-fresh,
                         "scope": "cached-corpus index preparation, not full cold embedding cost"}
        emit("indexed", phase=args.phase, dataset=dataset, system=name, **{k:indexes[name][k] for k in ["seconds","nodes","edges","vectors","fresh_embeddings"]})
    if native:
        assert baseline.graph_store._edges.keys() == base.local_graph.edges.keys()
    compact = general_framework_config(context_chars=3000)
    balanced = general_framework_config(context_chars=6000)
    direct = replace(compact, direct_seed_path_search=True)
    recall = replace(balanced, max_context_chars=10000, dense_source_candidates=64)
    profiles = {"capsule_compact":compact,"capsule_balanced":balanced,"semantic_graph_fast":direct,"capsule_source_recall":recall}
    if args.phase == "dev":
        cases = {"baseline":baseline, **{name:clone_pipeline(base,config=config) for name,config in profiles.items()}}
    else:
        config = profiles[selected]
        framework = clone_pipeline(base, config=config)
        cases = {"baseline":baseline,"framework":framework}
        if args.phase == "ablations":
            budget_baseline = copy.copy(baseline)
            budget_baseline.config = replace(baseline.config, max_context_chars=config.max_context_chars)
            budget_baseline.context_builder = copy.copy(baseline.context_builder)
            budget_baseline.context_builder.max_chars = config.max_context_chars
            budget_baseline.instrumentation = InMemoryComputeTracker(log_stages=False)
            cases["baseline_matched_budget"] = budget_baseline
            cases["without_graph_semantics"] = clone_pipeline(base,config=config,semantics=False)
            cases["legacy_source_fusion"] = clone_pipeline(base,config=replace(config,source_fusion_mode="rrf"))
            if native:
                cases["planner_enabled"] = clone_pipeline(base,config=config,planner=True)
                cases["rgcn_enabled"] = clone_pipeline(base,config=config,rgcn=True,embedding=embedding)
                cases["capsule_only"] = clone_pipeline(base,config=replace(config,retrieval_scope="capsules",direct_seed_path_search=False,seed_expansion_depth=0))
                cases["direct_graph_search"] = clone_pipeline(base,config=replace(config,direct_seed_path_search=True))
                direct_view = cases["direct_graph_search"]
                direct_view.capsule_index._ordered_ids = []
                direct_view.capsule_index._items = {}
                direct_view.capsule_index._retrieval_matrix = None
                # Ablate only three-hop questions, where attribution matters most.
                groups = {"metaqa_3hop":groups["metaqa_3hop"]}
            else:
                dense_view = clone_pipeline(base, config=config)
                dense_view.capsule_index._ordered_ids = []
                dense_view.capsule_index._items = {}
                dense_view.capsule_index._retrieval_matrix = None
                cases["dense_only"] = dense_view
    for name, pipeline in cases.items():
        if name in {"baseline", "baseline_matched_budget"}:
            continue
        if name != "planner_enabled":
            assert pipeline.relation_planner is None
        if name != "rgcn_enabled":
            assert not pipeline.capsule_index.structural_space_enabled
    # Warm both model runners and each retrieval path before timed execution.
    llm.generate('Return only {"answers": []}', system_prompt="Answer using only the supplied evidence.")
    for pipeline in cases.values():
        pipeline.retrieve("What evidence concerns [Aurora Observatory]?")
        pipeline.instrumentation.metrics.clear()
    gc.collect()
    return bundle, groups, cases, indexes, contract


def measure(name, pipeline, sample, contract, embedding, llm, cpu):
    embedding.query_usage.clear()
    pipeline.vector_store.reset_work()
    pipeline.instrumentation.metrics.clear()
    memory_before = psutil.virtual_memory().available
    before = cpu.snapshot()
    started = time.perf_counter()
    awake_started = awake_seconds()
    context = pipeline.retrieve(sample.question)
    retrieval_seconds = time.perf_counter()-started
    generated_at = time.perf_counter()
    response = llm.generate(evidence_qa_prompt(sample.question,context.context_text,answer_cardinality=contract),
                            system_prompt="Answer using only the supplied evidence.")
    generation_seconds = time.perf_counter()-generated_at
    elapsed = time.perf_counter()-started
    awake_elapsed = awake_seconds()-awake_started
    after = cpu.snapshot()
    memory_after = psutil.virtual_memory().available
    record = retrieval_record_from_output(system=name,sample=sample,output=context,latency_seconds=elapsed)
    record.generated_answer = response.text
    query_usage = list(embedding.query_usage)
    embedding_seconds = sum(max(0, u.get("total_duration",0)-u.get("load_duration",0)) for u in query_usage)/1e9
    llm_eval_seconds = (response.usage.get("prompt_eval_duration",0)+response.usage.get("eval_duration",0))/1e9
    matrix = getattr(getattr(pipeline,"capsule_index",None),"_retrieval_matrix",None)
    capsule_macs = int(matrix.shape[0]*matrix.shape[1]) if matrix is not None else 0
    # This counts dense-scoring MACs only, not all operations or GPU FLOPs.
    work = dict(pipeline.vector_store.work)
    work["capsule_scoring_macs"] = capsule_macs
    work["scoring_macs_estimate"] = work["dense_scoring_macs"]+capsule_macs
    record.details.update(generation_attempted=True,retrieval_seconds=retrieval_seconds,
        generation_seconds=generation_seconds,llm_usage=response.usage,embedding_usage=query_usage,
        embedding_service_seconds=embedding_seconds,llm_eval_seconds=llm_eval_seconds,
        model_service_seconds=embedding_seconds+llm_eval_seconds,query_work=work,
        available_ram_before=memory_before, available_ram_after=memory_after,
        system_suspend_seconds=max(0.0,elapsed-awake_elapsed),
        low_memory= min(memory_before,memory_after)<768*2**20,
        **cpu.difference(before,after))
    if hasattr(context,"answer_paths") and context.answer_paths:
        record.details["planner_symbolic_answer"] = json.dumps({"answers":sorted({str(p.nodes[-1].properties.get("name") or p.nodes[-1].id) for p in context.answer_paths if p.nodes})})
    return record


def score_records(records, samples):
    lookup={s.id:s for s in samples}
    return [evaluate_record(lookup[r.sample_id],r) for r in records]


def quality_summary(records, rows):
    summary=summarize_metrics(rows)
    summary.update({key:float(np.mean([r.details[key] for r in records])) for key in
        ["retrieval_seconds","generation_seconds","cpu_core_seconds","model_service_seconds","llm_eval_seconds","embedding_service_seconds"]})
    summary["mean_prompt_tokens"]=float(np.mean([r.details["llm_usage"].get("prompt_eval_count",0) for r in records]))
    summary["mean_output_tokens"]=float(np.mean([r.details["llm_usage"].get("eval_count",0) for r in records]))
    summary["mean_scoring_macs"]=float(np.mean([r.details["query_work"]["scoring_macs_estimate"] for r in records]))
    summary["unstable_cpu_counters"]=sum(not r.details["cpu_counter_stable"] for r in records)
    summary["output_limit_hits"]=sum(r.details["llm_usage"].get("done_reason")=="length" for r in records)
    return summary


def run(args, embedding, llm, manifest, selected):
    cpu=QueryCPUCounter()
    for dataset in args.datasets:
        bundle,groups,cases,indexes,contract=build_cases(dataset,args,embedding,llm,selected)
        for group,samples in groups.items():
            if args.phase=="ablations":
                samples=stratified_sample(samples,args.ablation_questions,key=sample_key,seed=2026)
            folder=Path(args.output)/args.phase/group
            folder.mkdir(parents=True,exist_ok=True)
            config={**manifest,"group":group,"answer_contract":contract,"index":indexes,
                    "corpus_documents":len(bundle.documents),"corpus_metadata":bundle.metadata,
                    "bundle_fingerprint":fingerprint_bundle(bundle,samples),"questions":len(samples),
                    "sample_ids":[s.id for s in samples],
                    "cases":{k:asdict(v.config) for k,v in cases.items()}}
            (folder/"run_config.json").write_text(json.dumps(config,indent=2),encoding="utf8")
            records=[]
            names=list(cases)
            with (folder/"checkpoint.jsonl").open("w",encoding="utf8") as checkpoint:
                for number,sample in enumerate(samples):
                    order=names[number%len(names):]+names[:number%len(names)]
                    for name in order:
                        record=measure(name,cases[name],sample,contract,embedding,llm,cpu)
                        records.append(record)
                        checkpoint.write(json.dumps(record.to_dict())+"\n")
                        checkpoint.flush()
                    if (number+1)%5==0 or number+1==len(samples):
                        emit("progress",phase=args.phase,dataset=group,completed=number+1,total=len(samples),systems=names)
            rows=score_records(records,samples)
            write_evaluation_report(folder,records=records,rows=rows,run_config=config)
            detailed={name:quality_summary([r for r in records if r.system==name],[r for r in rows if r["system"]==name]) for name in names}
            (folder/"compute_summary.json").write_text(json.dumps(detailed,indent=2),encoding="utf8")
            emit("group_complete",phase=args.phase,dataset=group,summary={name:{k:s.get(k) for k in ["exact_match","answer_set_f1","token_f1","latency_seconds","cpu_core_seconds","model_service_seconds"]} for name,s in detailed.items()})
        del cases,bundle
        gc.collect()


def select_development(args):
    folders=sorted((Path(args.output)/"dev").glob("*/compute_summary.json"))
    expected=5 if set(args.datasets)=={"metaqa","multihop_rag","2wiki"} else None
    if expected and len(folders)!=expected:
        raise RuntimeError("Development groups incomplete")
    profiles=defaultdict(list)
    for path in folders:
        summaries=json.loads(path.read_text(encoding="utf8"))
        baseline=summaries["baseline"]
        f1="answer_set_f1" if path.parent.name.startswith("metaqa") else "token_f1"
        for name,summary in summaries.items():
            if name=="baseline": continue
            em=retention(summary["exact_match"],baseline["exact_match"])
            f=retention(summary[f1],baseline[f1])
            accuracy=(em is None or em>=0.8) and (f is not None and f>=0.8)
            profiles[name].append({"group":path.parent.name,"em_retention":em,"f1_retention":f,
                "accuracy_point_pass":accuracy,"latency_ratio":summary["latency_seconds"]/baseline["latency_seconds"],
                "cpu_ratio":summary["cpu_core_seconds"]/max(baseline["cpu_core_seconds"],1e-12),
                "model_work_ratio":summary["model_service_seconds"]/baseline["model_service_seconds"]})
    ranking=[]
    for name,values in profiles.items():
        passes=sum(v["accuracy_point_pass"] for v in values)
        full=sum(v["accuracy_point_pass"] and v["latency_ratio"]<1 and v["cpu_ratio"]<1 and v["model_work_ratio"]<1 for v in values)
        ranking.append((full,passes,-float(np.mean([v["latency_ratio"]+v["model_work_ratio"] for v in values])),name))
    selected=max(ranking)[-1]
    output={"selected":selected,"development_results":dict(profiles),
            "selection":"maximize development groups meeting accuracy, latency, CPU and model-service criteria; then accuracy groups; then lower mean latency+model work",
            "all_accuracy_groups_pass":all(v["accuracy_point_pass"] and v["em_retention"] is not None for v in profiles[selected]),
            "note":"Zero baseline EM is uninformative, never evidence of EM retention; F1 must be nonzero and retained. Final evaluation reports this explicitly.",
            "frozen_source_fingerprint":_source_fingerprint()}
    (Path(args.output)/"selection.json").write_text(json.dumps(output,indent=2),encoding="utf8")
    emit("selected",**output)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase",choices=["dev","final","ablations"],required=True)
    parser.add_argument("--datasets",nargs="+",choices=["metaqa","multihop_rag","2wiki"],default=["metaqa","multihop_rag","2wiki"])
    parser.add_argument("--dev-questions",type=int,default=12)
    parser.add_argument("--questions",type=int,default=100)
    parser.add_argument("--ablation-questions",type=int,default=20)
    parser.add_argument("--wiki-dev-rows",type=int,default=100)
    parser.add_argument("--wiki-rows",type=int,default=200)
    parser.add_argument("--output",default="reports/framework_v8")
    args=parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA torch-gpu environment is required")
    for value in [args.dev_questions,args.questions,args.ablation_questions,args.wiki_dev_rows,args.wiki_rows]:
        if value<1: parser.error("Counts must be positive")
    if args.wiki_rows<args.questions:
        parser.error("Fixed 2Wiki corpus rows must cover the requested evaluation questions")
    torch.set_num_threads(4)
    torch.manual_seed(42); np.random.seed(42); random.seed(42)
    embedding=MeasuredEmbedding(OllamaEmbeddingAdapter(OllamaEmbeddingConfig(model="nomic-embed-text",base_url="http://127.0.0.1:11434",keep_alive="30m",batch_size=64,options={"num_gpu":999},timeout_seconds=180)),
        cache_path=ROOT/"artifacts/cache/embeddings.sqlite3",namespace=local_embedding_cache_namespace("nomic-embed-text"),model_name="nomic-embed-text",cache_queries=False)
    llm=OllamaLLM(OllamaLLMConfig(model="qwen2:1.5b",base_url="http://127.0.0.1:11434",temperature=0,num_predict=512,keep_alive="30m",timeout_seconds=180,default_options={"num_gpu":999,"num_ctx":8192,"num_batch":128,"seed":42}))
    output=Path(args.output); output.mkdir(parents=True,exist_ok=True)
    selected=None
    if args.phase!="dev":
        selection=json.loads((output/"selection.json").read_text(encoding="utf8"))
        selected=selection["selected"]
        if selection["frozen_source_fingerprint"]!=_source_fingerprint():
            raise RuntimeError("Source changed after development selection; do not silently evaluate a different framework")
    with urllib.request.urlopen("http://127.0.0.1:11434/api/tags",timeout=10) as response:
        models=json.load(response)["models"]
    manifest={"created_utc":datetime.now(timezone.utc).isoformat(),"phase":args.phase,"arguments":vars(args),
        "selected_profile":selected,"source_fingerprint":_source_fingerprint(),
        "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "gpu":torch.cuda.get_device_name(0),"torch_version":torch.__version__,"model_digests":{m["name"]:m["digest"] for m in models},
        "common_llm":{"model":"qwen2:1.5b","temperature":0,"seed":42,"num_ctx":8192,"num_predict":512,"num_batch":128},
        "resource_controls":{"process_local_prevent_sleep":True,"common_prefill_batch":128,"per_query_ram_and_suspend_telemetry":True},
        "query_cache":False,"baseline":"corrected repository dense-plus-graph baseline; not Microsoft GraphRAG",
        "primary_rule":"one shared planner-free, R-GCN-free retrieval config; adapters and declared answer contracts only differ",
        "acceptance":"retain at least 80% of baseline EM and F1 (zero denominator unassessable), faster total query latency, lower measured host CPU and model-service proxy",
        "compute_limits":"CPU core-seconds measured for driver+Ollama process tree; reported model-service time and scoring MACs are proxies, not GPU FLOPs or energy",
        "sample_policy":"stratified with fixed seed 2026; final MetaQA/MultiHop questions exclude prior matched_v7 retrieval IDs"}
    with threadpool_limits(limits=4), prevent_sleep():
        manifest["threadpools"]=threadpool_info()
        (output/f"protocol_{args.phase}.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
        emit("started",phase=args.phase,selected=selected,datasets=args.datasets)
        run(args,embedding,llm,manifest,selected)
        if args.phase=="dev": select_development(args)
    emit("complete",phase=args.phase)

if __name__=="__main__":
    main()