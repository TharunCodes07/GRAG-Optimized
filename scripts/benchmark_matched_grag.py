"""Matched repository GraphRAG benchmark: uncached retrieval and common-generator QA.

No gold labels enter retrieval or generation. Sampling and scoring use held-out
labels. MetaQA shares one full native KB across hops; MultiHop-RAG uses all docs.
"""
from __future__ import annotations
import os
for variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '4'
import argparse
from collections import defaultdict
from dataclasses import asdict, replace
from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import random
import sqlite3
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from threadpoolctl import threadpool_limits, threadpool_info
from scripts.run_grag_evaluation import DATASETS, _source_fingerprint, _file_fingerprint
from src.adapters.datasets import get_dataset_adapter
from src.adapters.datasets.sampling import stratified_sample
from src.adapters.embedding import CachingEmbeddingAdapter, OllamaEmbeddingAdapter, OllamaEmbeddingConfig, local_embedding_cache_namespace
from src.adapters.llm import OllamaLLM, OllamaLLMConfig
from src.adapters.storage.graph_store import InMemoryGraphStore
from src.adapters.storage.vector_store import NumpyVectorStore
from src.compute_eval import InMemoryComputeTracker
from src.evaluation import fingerprint_bundle, evaluate_record
from src.evaluation.runner import retrieval_record_from_output, write_evaluation_report
from src.g_rag import GraphRAG
from src.helpers.qa_prompt import evidence_qa_prompt, QA_PROMPT_VERSION
from src.optimized_grag import OptimizedGraphRAG


def emit(event, **values):
    print(json.dumps({'event': event, **values}), flush=True)


class BenchmarkEmbedding(CachingEmbeddingAdapter):
    """Reuse matching historical corpus vectors read-only; never cache queries."""
    def __init__(self, *args, seed_cache=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.seed_cache = Path(seed_cache).resolve() if seed_cache else None
        self.seeded_vectors = 0
        self.fresh_vectors = 0

    def _load_vectors(self, keys):
        cached = super()._load_vectors(keys)
        missing = sorted(keys - cached.keys())
        if not missing or self.seed_cache is None:
            return cached
        extra = {}
        uri = self.seed_cache.as_uri() + '?mode=ro&immutable=1'
        with sqlite3.connect(uri, uri=True) as connection:
            for start in range(0, len(missing), 800):
                batch = missing[start:start + 800]
                placeholders = ','.join('?' for _ in batch)
                for key, vector in connection.execute(
                    f'SELECT text_key,vector_json FROM embeddings WHERE namespace=? AND text_key IN ({placeholders})',
                    [self.namespace, *batch],
                ):
                    extra[key] = json.loads(vector)
        self.seeded_vectors += len(extra)
        self._store_vectors(extra)
        cached.update(extra)
        return cached

    def embed_texts(self, texts):
        result = super().embed_texts(texts)
        self.fresh_vectors += result.usage.get('embedding_cache_misses', 0)
        return result


def load_corpus(name, args):
    if name == 'metaqa':
        bundle = None
        groups = {}
        for hop in (1, 2, 3):
            loaded = get_dataset_adapter('metaqa', hop=f'{hop}-hop', split='test').load(limit_eval_samples=args.questions)
            groups[f'metaqa_{hop}hop'] = loaded.eval_samples
            if bundle is None:
                bundle = loaded
            else:
                assert [e.id for e in loaded.graph_edges] == [e.id for e in bundle.graph_edges]
        preset = dict(DATASETS['metaqa_1hop'])
    else:
        preset = dict(DATASETS[name])
        bundle = get_dataset_adapter('multihop_rag', split='test').load(limit_documents=None, limit_eval_samples=args.document_questions)
        groups = {'multihop_rag': bundle.eval_samples}
    return preset, bundle, groups


def make_pipelines(name, args, embedding, llm, phase):
    preset, bundle, groups = load_corpus(name, args)
    corpus_hash = fingerprint_bundle(bundle, [])
    cache_key = hashlib.sha256((corpus_hash + embedding.namespace + 'matched_v1').encode()).hexdigest()
    normal_config = replace(preset['normal_config'], max_context_chars=12000)
    optimized_config = replace(preset['optimized_config'], max_context_chars=12000, semantic_routing=True, answer_mode='symbolic' if name == 'metaqa' else 'llm')
    normal = GraphRAG(
        graph_store=InMemoryGraphStore(), vector_store=NumpyVectorStore(cache_directory=ROOT/'artifacts/cache/matched_v7/vector_indexes'/cache_key),
        embedding_adapter=embedding, llm=llm, config=normal_config,
        instrumentation=InMemoryComputeTracker(log_stages=False),
    )
    optimized = OptimizedGraphRAG(
        graph_store=InMemoryGraphStore(), vector_store=NumpyVectorStore(),
        embedding_adapter=embedding, llm=llm, config=optimized_config,
        instrumentation=InMemoryComputeTracker(log_stages=False),
    )
    pipelines = {'normal_grag': normal, 'optimized_grag': optimized}
    index = {}
    for system, pipeline in pipelines.items():
        start = time.perf_counter()
        seeded, fresh = embedding.seeded_vectors, embedding.fresh_vectors
        report = pipeline.index_dataset_bundle(bundle, include_documents=(system == 'normal_grag' or name != 'metaqa'))
        seconds = time.perf_counter() - start
        store = pipeline.graph_store
        vs = pipeline.vector_store
        matrix = getattr(vs, '_matrix', None)
        vector_bytes = (matrix.nbytes if matrix is not None else 0) + sum(a.nbytes for a in getattr(vs, '_pending_matrices', []))
        index[system] = {
            'seconds': seconds, 'report': asdict(report),
            'nodes': len(store._nodes), 'edges': len(store._edges),
            'dense_vectors': len(vs._documents), 'dense_matrix_bytes': vector_bytes,
            'historical_vectors_imported': embedding.seeded_vectors - seeded,
            'fresh_corpus_embeddings': embedding.fresh_vectors - fresh,
            'persistent_vector_cache_loaded': vs.cache_loaded,
            'protocol': 'index build/reload with content-addressed corpus embeddings; not cold embedding inference',
        }
        if system == 'optimized_grag':
            index[system]['capsule_matrix_bytes'] = pipeline.capsule_index._retrieval_matrix.nbytes
        emit('indexed', phase=phase, dataset=name, system=system, seconds=seconds,
             imported=index[system]['historical_vectors_imported'], fresh=index[system]['fresh_corpus_embeddings'])
    if name == 'metaqa':
        assert normal.graph_store._edges.keys() == optimized.local_graph.edges.keys()
        assert normal.graph_store._nodes.keys() == optimized.local_graph.nodes.keys()
    for pipeline in pipelines.values():
        for _ in range(2):
            pipeline.retrieve('What evidence concerns [The Matrix]?')
        pipeline.instrumentation.metrics.clear()
    gc.collect()
    return bundle, groups, pipelines, index


def execute(pipelines, name, sample, *, symbolic=False):
    pipeline = pipelines['normal_grag' if name == 'normal_grag' else 'optimized_grag']
    planner = getattr(pipeline, 'relation_planner', None)
    if name == 'optimized_no_planner':
        pipeline.relation_planner = None
    pipeline.instrumentation.metrics.clear()
    start = time.perf_counter()
    try:
        output = pipeline.answer(sample.question) if symbolic else pipeline.retrieve(sample.question)
    finally:
        if name == 'optimized_no_planner':
            pipeline.relation_planner = planner
    seconds = time.perf_counter() - start
    record = retrieval_record_from_output(system=name, sample=sample, output=output, latency_seconds=seconds)
    if hasattr(output, 'usage'):
        record.details['answer_usage'] = output.usage
    return record


def write_group(folder, records, samples, config):
    by_id = {s.id:s for s in samples}
    rows = [evaluate_record(by_id[r.sample_id], r) for r in records]
    write_evaluation_report(folder, records=records, rows=rows, run_config=config)


def run_retrieval(args, embedding, llm, manifest):
    for dataset in args.datasets:
        bundle, groups, pipelines, index = make_pipelines(dataset, args, embedding, llm, 'retrieval')
        for group, samples in groups.items():
            systems = ['normal_grag','optimized_grag'] + (['optimized_no_planner'] if dataset == 'metaqa' else [])
            config = {**manifest, 'phase':'retrieval', 'dataset':group, 'questions':len(samples),
                      'bundle_fingerprint':fingerprint_bundle(bundle,samples), 'index':index,
                      'runtime_configs':{k:asdict(v.config) for k,v in pipelines.items()},
                      'order':'rotate first system by question; sequential execution; fresh query embeddings every call'}
            records = []
            raw_path = Path(args.output)/'retrieval'/group/'checkpoint.jsonl'
            raw_path.parent.mkdir(parents=True, exist_ok=True)
            with raw_path.open('w',encoding='utf8') as checkpoint:
                for number, sample in enumerate(samples):
                    order = systems[number % len(systems):] + systems[:number % len(systems)]
                    for system in order:
                        record = execute(pipelines, system, sample, symbolic=(dataset == 'metaqa' and system == 'optimized_grag'))
                        records.append(record)
                        checkpoint.write(json.dumps(record.to_dict())+'\n')
                    if (number+1)%25 == 0 or number+1 == len(samples):
                        checkpoint.flush()
                        emit('retrieval_progress', dataset=group, completed=number+1, total=len(samples))
            write_group(raw_path.parent, records, samples, config)
        del pipelines, bundle
        gc.collect()


def run_generation(args, embedding, llm, manifest):
    emit('llm_warmup', model=args.llm_model)
    llm.generate('Return only this JSON: {"answers": []}', system_prompt='Answer using only the supplied evidence.')
    for dataset in args.datasets:
        bundle, groups, pipelines, index = make_pipelines(dataset,args,embedding,llm,'generation')
        for group, all_samples in groups.items():
            samples = stratified_sample(all_samples, args.generation_questions, key=lambda s:s.metadata.get('question_type') or '')
            systems = ['normal_grag','optimized_grag'] + (['optimized_no_planner'] if group == 'metaqa_3hop' else [])
            config = {**manifest, 'phase':'common_generator', 'dataset':group, 'questions':len(samples),
                      'bundle_fingerprint':fingerprint_bundle(bundle,samples), 'index':index,
                      'system_prompt':'Answer using only the supplied evidence.',
                      'order':'rotate first system by question; fresh retrieval immediately followed by identical generator; no answer/result cache',
                      'latency_protocol':'wall clock for fresh retrieval plus LLM request; warm models; indexing and scoring excluded',
                      'runtime_configs':{k:asdict(v.config) for k,v in pipelines.items()}}
            folder = Path(args.output)/'generation'/group
            folder.mkdir(parents=True, exist_ok=True)
            records = []
            with (folder/'checkpoint.jsonl').open('w',encoding='utf8') as checkpoint:
                for number, sample in enumerate(samples):
                    order=systems[number % len(systems):]+systems[:number % len(systems)]
                    for system in order:
                        # Timing includes record construction between retrieval and LLM;
                        # neither gold answers nor metric computation is in this span.
                        start=time.perf_counter()
                        record=execute(pipelines,system,sample)
                        retrieval_seconds=record.latency_seconds
                        prompt=evidence_qa_prompt(sample.question,record.context_text,answer_cardinality='set' if dataset=='metaqa' else 'auto')
                        generated_at=time.perf_counter()
                        response=llm.generate(prompt,system_prompt='Answer using only the supplied evidence.')
                        generation_seconds=time.perf_counter()-generated_at
                        record.latency_seconds=time.perf_counter()-start
                        record.generated_answer=response.text
                        record.details.update(generation_attempted=True, retrieval_seconds=retrieval_seconds,
                                              generation_seconds=generation_seconds, llm_usage=response.usage,
                                              timing='fresh retrieval plus identical common generator')
                        records.append(record)
                        checkpoint.write(json.dumps(record.to_dict())+'\n')
                        checkpoint.flush()
                    if (number+1)%5==0 or number+1==len(samples):
                        write_group(folder,records,samples,config)
                        emit('generation_progress',dataset=group,completed=number+1,total=len(samples))
            write_group(folder,records,samples,config)
        del pipelines,bundle
        gc.collect()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--datasets',nargs='+',choices=['metaqa','multihop_rag'],default=['metaqa','multihop_rag'])
    parser.add_argument('--questions',type=int,default=200)
    parser.add_argument('--document-questions',type=int,default=100)
    parser.add_argument('--generation-questions',type=int,default=50)
    parser.add_argument('--phase',choices=['retrieval','generation','all'],default='all')
    parser.add_argument('--embedding-model',default='nomic-embed-text')
    parser.add_argument('--llm-model',default='qwen2:1.5b')
    parser.add_argument('--ollama-url',default='http://127.0.0.1:11434')
    parser.add_argument('--read-only-embedding-cache')
    parser.add_argument('--output',default='reports/matched_v7')
    args=parser.parse_args()
    if min(args.questions,args.document_questions,args.generation_questions)<1:
        parser.error('question counts must be positive')
    if not torch.cuda.is_available():
        raise RuntimeError('This benchmark requires the user-requested torch-gpu environment with CUDA')
    torch.set_num_threads(4)
    torch.manual_seed(42)
    np.random.seed(42)
    random.seed(42)
    embedding=BenchmarkEmbedding(
        OllamaEmbeddingAdapter(OllamaEmbeddingConfig(model=args.embedding_model,base_url=args.ollama_url,
            keep_alive='30m',batch_size=128,options={'num_gpu':999},timeout_seconds=180)),
        cache_path=ROOT/'artifacts/cache/embeddings.sqlite3',namespace=local_embedding_cache_namespace(args.embedding_model),
        model_name=args.embedding_model,cache_queries=False,seed_cache=args.read_only_embedding_cache,
    )
    llm=OllamaLLM(OllamaLLMConfig(model=args.llm_model,base_url=args.ollama_url,temperature=0.0,
        num_predict=512,keep_alive='30m',timeout_seconds=180,
        default_options={'num_gpu':999,'num_ctx':8192,'seed':42}))
    with urllib.request.urlopen(args.ollama_url+'/api/tags',timeout=10) as response:
        tags=json.load(response)
    models={m['name']:m['digest'] for m in tags['models']}
    manifest={
        'created_utc':datetime.now(timezone.utc).isoformat(), 'arguments':vars(args),
        'source_fingerprint':_source_fingerprint(), 'benchmark_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'model_digests':models,'torch_version':torch.__version__,'gpu':torch.cuda.get_device_name(0),
        'embedding_model':args.embedding_model,'llm_model':args.llm_model,
        'embedding_namespace':embedding.namespace,'query_cache':False,'context_budget_chars':12000,
        'llm_options':{**llm.config.default_options,'temperature':0,'num_predict':512},
        'qa_prompt_version':QA_PROMPT_VERSION,'seed':42,
        'baseline':'repository dense-plus-graph GraphRAG; not Microsoft community-summary GraphRAG',
        'structural_artifact':None,'semantic_routing':True,
        'planner_artifact_fingerprint':_file_fingerprint([ROOT/'artifacts/models/relation_plan_v6.npz',ROOT/'artifacts/models/relation_plan_v6.json']),
        'selection':'complete-split proportional question-type stratification; fixed seed; labels used only for sampling and scoring',
        'baseline_audit_fixes':['retain edges within the selected node budget','missing display-name fallback','no exact-entity bonus for stopword-only names'],
    }
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=4):
        manifest['cpu_threadpools']=threadpool_info()
        (output/'protocol.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
        emit('protocol',datasets=args.datasets,questions_per_hop=args.questions,document_questions=args.document_questions,
             generation_questions=args.generation_questions,model=args.llm_model,gpu=manifest['gpu'])
        if args.phase in ['retrieval','all']:
            run_retrieval(args,embedding,llm,manifest)
        if args.phase in ['generation','all']:
            run_generation(args,embedding,llm,manifest)
    emit('complete',output=str(output))

if __name__=='__main__':
    main()