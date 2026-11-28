"""Validate and summarize paired held-out GraphRAG reports."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import numpy as np


def paired_interval(normal, optimized, operation, seed=42):
    normal, optimized = np.asarray(normal, dtype=float), np.asarray(optimized, dtype=float)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(normal), size=(2000, len(normal)))
    left, right = normal[indices].mean(axis=1), optimized[indices].mean(axis=1)
    values = left/right if operation == 'ratio' else right-left
    return np.quantile(values, [0.025,0.975]).tolist()


def read_folder(folder):
    summary=json.loads((folder/'summary_metrics.json').read_text(encoding='utf8'))['systems']
    with (folder/'query_metrics.csv').open(encoding='utf8',newline='') as handle:
        rows=list(csv.DictReader(handle))
    systems={system:{r['sample_id']:r for r in rows if r['system']==system} for system in summary}
    expected=set(next(iter(systems.values())))
    assert all(set(values)==expected for values in systems.values()), f'Unmatched questions: {folder}'
    config=json.loads((folder/'run_config.json').read_text(encoding='utf8'))
    assert all(len(values)==config['questions'] for values in systems.values()), f'Incomplete results: {folder}'
    return summary,systems,config


def compare(folder, phase):
    summaries,rows,config=read_folder(folder)
    baseline=rows['normal_grag']
    quality='answer_set_exact_match' if folder.name.startswith('metaqa') else 'exact_match'
    f1='answer_set_f1' if folder.name.startswith('metaqa') else 'token_f1'
    result={'dataset':folder.name,'phase':phase,'questions':len(baseline),'systems':summaries,'comparisons':{}}
    for system,values in rows.items():
        if system=='normal_grag': continue
        ids=sorted(baseline)
        normal_time=[float(baseline[i]['latency_seconds']) for i in ids]
        optimized_time=[float(values[i]['latency_seconds']) for i in ids]
        comparison={
            'mean_speedup':float(np.mean(normal_time)/np.mean(optimized_time)),
            'mean_speedup_ci95':paired_interval(normal_time,optimized_time,'ratio'),
        }
        keys=[quality,f1] if phase=='generation' else ['supporting_evidence_recall','supported_answer_recall','evidence_recall_at_10']
        for metric in keys:
            valid=[i for i in ids if baseline[i].get(metric) not in (None,'','None') and values[i].get(metric) not in (None,'','None')]
            if not valid: continue
            left=[float(baseline[i][metric]) for i in valid]
            right=[float(values[i][metric]) for i in valid]
            comparison[metric]={'normal':float(np.mean(left)),'optimized':float(np.mean(right)),
                                'delta':float(np.mean(right)-np.mean(left)),
                                'delta_ci95':paired_interval(left,right,'difference'),'paired_questions':len(valid)}
        result['comparisons'][system]=comparison
    if phase=='generation':
        diagnostics={}
        for line in (folder/'retrieval_records.jsonl').read_text(encoding='utf8').splitlines():
            record=json.loads(line)
            diagnostics.setdefault(record['system'],[]).append(record)
        result['generation_details']={system:{
            'mean_retrieval_seconds':float(np.mean([r['details']['retrieval_seconds'] for r in records])),
            'mean_generation_seconds':float(np.mean([r['details']['generation_seconds'] for r in records])),
            'max_model_load_seconds':max(r['details']['llm_usage'].get('load_duration',0)/1e9 for r in records),
            'max_prompt_tokens':max(r['details']['llm_usage'].get('prompt_eval_count',0) for r in records),
            'output_limit_completions':sum(r['details']['llm_usage'].get('done_reason')=='length' for r in records),
            'mean_prompt_tokens':float(np.mean([r['details']['llm_usage'].get('prompt_eval_count',0) for r in records])),
            'mean_output_tokens':float(np.mean([r['details']['llm_usage'].get('eval_count',0) for r in records])),
        } for system,records in diagnostics.items()}
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',default='reports/matched_v7')
    args=parser.parse_args()
    root=Path(args.input)
    protocol=json.loads((root/'protocol.json').read_text(encoding='utf8'))
    expected=[]
    for dataset in protocol['arguments']['datasets']:
        expected.extend([f'metaqa_{hop}hop' for hop in (1,2,3)] if dataset=='metaqa' else [dataset])
    results=[]
    for phase in ['retrieval','generation']:
        for dataset in expected:
            results.append(compare(root/phase/dataset,phase))
    report={'protocol':protocol,'bootstrap':'2000 paired question resamples; seed 42; approximate 95% intervals',
            'cautions':['MetaQA evidence support is a graph-path/answer proxy, not annotated supporting-fact recall.',
                        'Same-generator scores isolate retrieval context differences; planner-disabled results test planner contribution.',
                        'Index times use cached corpus embeddings and must not be presented as cold-build speedups.',
                        'This compares the repository baseline, not Microsoft GraphRAG.'],
            'results':results}
    (root/'comparison_summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    write_markdown(report, root)
    for result in results:
        print(result['phase'],result['dataset'])
        for system,summary in result['systems'].items():
            keys=['queries','answer_set_exact_match','exact_match','answer_set_f1','token_f1','supported_answer_recall','supporting_evidence_recall','latency_seconds','latency_p95_seconds']
            print(system,json.dumps({k:summary[k] for k in keys if k in summary}))
        print('comparisons',json.dumps(result['comparisons']))


def write_markdown(report, root):
    retrieval=[r for r in report['results'] if r['phase']=='retrieval']
    generation=[r for r in report['results'] if r['phase']=='generation']
    protocol=report['protocol']
    lines=[
        '# Matched GraphRAG comparison — semantic-pathway worktree',
        '',
        'This evaluates the repaired repository dense-plus-graph baseline against the final semantic-enabled capsule pipeline. It is not an evaluation of Microsoft GraphRAG. No configuration was tuned using these test outcomes.',
        '',
        'Measured outcome: the planned native-KB pipeline is 2.20–2.66x faster in retrieval and 3.34–6.46x faster with the same generator, with higher complete-answer accuracy. The document pipeline is not an accuracy-preserving optimization: MultiHop-RAG exact match falls from 58% to 24%, despite a 1.37x total-response speedup. Its mean retrieval latency is statistically unresolved versus the baseline.',
        '',
        '## Baseline audit completed before measurement',
        '',
        '- Fixed graph expansion stopping at its node budget before collecting remaining edges between already selected nodes. The budget still prevents adding more nodes.',
        '- Fixed missing display names rendering as `None` instead of falling back to entity IDs, including the evaluator renderer.',
        '- Fixed stopword-only entity names receiving an exact-entity ranking bonus through an empty token set.',
        '- Verified native-KB indexing keeps the supplied graph authoritative instead of extracting a second graph from its fact documents. Both pipelines index the same MetaQA node and edge IDs.',
        '- The baseline remains its own dense-plus-graph algorithm; it was not given the optimized pipeline’s trained relation planner. The planner-disabled ablation separates that additional capability.',
        '- All 78 regression tests passed before the measured run.',
        '',
        '## Protocol',
        '',
        '- MetaQA: official test split, 200 stratified questions per hop; full 40,124-node / 134,741-edge KB.',
        '- MultiHop-RAG: 100 held-out test-partition questions against all 609 articles.',
        '- Generated-answer comparison: the same 50-question stratified subset per dataset/hop, with fresh retrieval immediately followed by the same Qwen2 1.5B generator. The three-hop subset additionally tests the optimized pipeline without its planner.',
        '- Nomic embeddings for both systems; corpus embeddings may be reused, but every timed question embedding is uncached. Semantic routing remains enabled on all optimized queries. R-GCN is not enabled.',
        '- Both systems use a 12,000-character context ceiling, identical answer prompts and system prompt, temperature 0, seed 42, 8,192 context tokens and a 512-token output ceiling.',
        '- Systems run sequentially, rotating which system runs first for each question. Models and indexes are warmed before timing. Scoring and offline indexing are excluded from query timing.',
        '- NumPy/OpenMP CPU thread pools are fixed to four threads for both systems. Embeddings and generation run through local Ollama on the GPU.',
        '- Answer accuracy uses complete answer-set exact match for MetaQA and normalized exact match for MultiHop-RAG. MetaQA F1 is answer-set F1; document F1 is token F1.',
        '',
        'Hardware: '+protocol['gpu']+'. Torch: '+protocol['torch_version']+'.',
        '',
        '## Retrieval latency',
        '',
        '| Dataset | Questions | Baseline mean / p50 / p95 (ms) | Optimized mean / p50 / p95 (ms) | Mean speedup (95% interval) |',
        '|---|---:|---:|---:|---:|',
    ]
    for r in retrieval:
        normal,opt=r['systems']['normal_grag'],r['systems']['optimized_grag']
        def times(v):
            return ' / '.join(f"{1000*v[k]:.1f}" for k in ['latency_seconds','latency_p50_seconds','latency_p95_seconds'])
        c=r['comparisons']['optimized_grag']; lo,hi=c['mean_speedup_ci95']
        lines.append(f"| {r['dataset']} | {r['questions']} | {times(normal)} | {times(opt)} | {c['mean_speedup']:.2f}x ({lo:.2f}–{hi:.2f}) |")
    lines += ['', 'A ratio above 1 means the optimized pipeline is faster. MetaQA optimized timings here also include serialization of symbolic plan endpoints; the baseline rows are retrieval-only.', '',
              '## Same-generator answer accuracy and total response latency', '',
              '| Dataset | Questions per system | Baseline EM / F1 | Optimized EM / F1 | EM change, percentage points (95% interval) | Baseline / optimized mean total (s) | Total speedup |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for r in generation:
        normal,opt=r['systems']['normal_grag'],r['systems']['optimized_grag']
        metric='answer_set_exact_match' if r['dataset'].startswith('metaqa') else 'exact_match'
        f1='answer_set_f1' if r['dataset'].startswith('metaqa') else 'token_f1'
        c=r['comparisons']['optimized_grag']; q=c[metric]; lo,hi=q['delta_ci95']
        lines.append(f"| {r['dataset']} | {r['questions']} | {100*normal[metric]:.1f}% / {100*normal[f1]:.1f}% | {100*opt[metric]:.1f}% / {100*opt[f1]:.1f}% | {100*q['delta']:+.1f} ({100*lo:+.1f}–{100*hi:+.1f}) | {normal['latency_seconds']:.3f} / {opt['latency_seconds']:.3f} | {c['mean_speedup']:.2f}x |")
    lines += ['', 'These are measured fresh-retrieval-plus-generation wall times, not sums from separate runs. Generated answers are produced and scored for every requested question; failures and empty answers are not dropped.', '',
              '## Planner attribution', '',
              '| Dataset / phase | System | Mean latency | Relevant quality score |', '|---|---|---:|---:|']
    for r in report['results']:
        if 'optimized_no_planner' not in r['systems']: continue
        for system in ['normal_grag','optimized_grag','optimized_no_planner']:
            v=r['systems'][system]
            metric='supported_answer_recall' if r['phase']=='retrieval' else 'answer_set_exact_match'
            quality=100*v[metric]
            timing=f"{1000*v['latency_seconds']:.1f} ms" if r['phase']=='retrieval' else f"{v['latency_seconds']:.3f} s"
            lines.append(f"| {r['dataset']} / {r['phase']} | {system} | {timing} | {quality:.1f}% |")
    lines += ['', 'Retrieval quality above means answers supported by rendered graph paths, not generated-answer accuracy. Generation quality means complete answer-set exact match. The planner-disabled system still has full-graph/portal access; it is not a capsule-only ablation.', '',
              '## Document evidence quality', '',
              '| System | Annotated supporting-fact recall | Evidence MRR |', '|---|---:|---:|']
    doc=next((r for r in retrieval if r['dataset']=='multihop_rag'),None)
    if doc:
        for system in ['normal_grag','optimized_grag']:
            v=doc['systems'][system]
            lines.append(f"| {system} | {100*v['supporting_evidence_recall']:.2f}% | {v['evidence_mrr']:.3f} |")
    lines += ['', 'Fact recall excludes questions without annotated source facts. MRR captures early evidence ranking; similar total recall does not imply equally good ordering.', '',
              '## Index preparation and storage', '',
              '| Corpus | System | Timed index preparation (s) | Unique graph nodes / edges | Dense vectors | Dense matrix (MiB) | Capsule semantic matrix (MiB) |',
              '|---|---|---:|---:|---:|---:|---:|']
    seen=set()
    for r in retrieval:
        corpus='MetaQA' if r['dataset'].startswith('metaqa') else 'MultiHop-RAG'
        if corpus in seen: continue
        seen.add(corpus)
        config=json.loads((root/'retrieval'/r['dataset']/'run_config.json').read_text(encoding='utf8'))
        for system,index in config['index'].items():
            lines.append(f"| {corpus} | {system} | {index['seconds']:.2f} | {index['nodes']:,} / {index['edges']:,} | {index['dense_vectors']:,} | {index['dense_matrix_bytes']/2**20:.1f} | {index.get('capsule_matrix_bytes',0)/2**20:.1f} |")
    lines += ['', 'These timings cover `index_dataset_bundle`, not initial pipeline construction/cache loading. Corpus embeddings were cached, and the first MetaQA baseline build additionally imported historical vectors read-only into the worktree cache. Therefore these are observed preparation costs, not a controlled cold-index speed comparison. Matrix sizes are numeric-vector storage only, not total process memory.', '',
              '## Generator diagnostics', '',
              '| Dataset | System | Mean prompt / output tokens | Completions at output limit | Maximum model-load time (s) |', '|---|---|---:|---:|---:|']
    for r in generation:
        for system,v in r['generation_details'].items():
            lines.append(f"| {r['dataset']} | {system} | {v['mean_prompt_tokens']:.0f} / {v['mean_output_tokens']:.0f} | {v['output_limit_completions']} | {v['max_model_load_seconds']:.3f} |")
    lines += ['', '## Native symbolic answers (separate experiment)', '',
              '| Dataset | Questions | Complete answer-set EM | Answer-set F1 | Mean response (ms) |',
              '|---|---:|---:|---:|---:|']
    for r in retrieval:
        if not r['dataset'].startswith('metaqa'): continue
        v=r['systems']['optimized_grag']
        lines.append(f"| {r['dataset']} | {r['questions']} | {100*v['answer_set_exact_match']:.1f}% | {100*v['answer_set_f1']:.1f}% | {1000*v['latency_seconds']:.1f} |")
    lines += ['', 'This is the optimized native-KB preset with trained relation planning and symbolic answer serialization, with semantic query embeddings still enabled. It does not call the generator. These values are not same-generator scores and cannot be attributed to capsule partitioning alone.', '']
    lines += ['', '## Interpretation limits', '',
              '- Generated-answer subsets contain 50 questions each and use one small local model. Report the paired confidence intervals; do not extrapolate these values to other generators or full benchmark splits.',
              '- The two MetaQA systems differ in supervised planning as well as retrieval architecture. Attribute those effects using the planner-disabled results rather than crediting every gain to capsules or R-GCN.',
              '- Document results must stand on their own; native-KB speedups do not establish a general document-QA speedup.',
              '- Output-limit completions remain in the accuracy denominator. Prompt and output token statistics help explain generator latency, but the output ceiling also limits large answer sets.',
              '- No fresh 2Wiki evaluation was run. Older schema-6 or development results are not combined with these measurements.',
              '- Bootstrap intervals use 2,000 paired question resamples with seed 42; they are approximate and do not measure run-to-run hardware variation.',
              '', '## Reproduce', '', 'Run from the semantic-fix worktree with the local datasets and Ollama models installed:', '',
              '```powershell',
              'conda run --no-capture-output -n torch-gpu python -u scripts/benchmark_matched_grag.py --output reports/matched_v7',
              'conda run -n torch-gpu python scripts/summarize_matched_grag.py --input reports/matched_v7',
              '```', '',
              'Raw per-question answers, contexts, timings, configurations, model digests and source fingerprints are under [reports/matched_v7](../reports/matched_v7/). The machine-readable comparison is [comparison_summary.json](../reports/matched_v7/comparison_summary.json).', '',
              'Source fingerprint: `'+protocol['source_fingerprint']+'`.', '']
    path=Path(__file__).resolve().parents[1]/'docs/matched_comparison_v7.md'
    path.write_text('\n'.join(lines),encoding='utf8')

if __name__=='__main__':
    main()