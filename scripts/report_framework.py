"""Create the human-readable final study from the archived paired analysis."""
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'reports/framework_v8'
G=['metaqa_1hop','metaqa_2hop','metaqa_3hop','multihop_rag','2wiki']
N={'metaqa_1hop':'MetaQA 1-hop','metaqa_2hop':'MetaQA 2-hop','metaqa_3hop':'MetaQA 3-hop','multihop_rag':'MultiHop-RAG','2wiki':'2Wiki bounded corpus'}

def j(p):return json.loads(p.read_text(encoding='utf8'))
def pct(x):return 'undefined' if x is None else f'{100*x:.1f}%'
def num(x):return 'undefined' if x is None else f'{x:.2f}'
def interval(x,scale=1):return 'undefined' if x is None else f'[{x[0]*scale:.2f}, {x[1]*scale:.2f}]'
def table(h,rows):return '\n'.join(['| '+' | '.join(map(str,h))+' |','|'+'|'.join(['---']*len(h))+'|',*['| '+' | '.join(map(str,r))+' |' for r in rows]])+'\n'
def clean(t):return str(t).replace('|','/').replace('\n',' ')[:700]

def main():
 a=j(R/'analysis.json');audit=j(R/'sampling_audit.json');sel=j(R/'selection.json');protocol=j(R/'protocol_final.json');s=[]
 def add(t):s.append(t+'\n')
 add('# Planner-free capsule GraphRAG: final analysis')
 add('Study version: framework_v8. Final configuration: capsule_balanced. Hardware: RTX 4050 Laptop GPU (6 GB), 16 GB host RAM, torch-gpu Python / PyTorch 2.9.1+cu128. This report is paired with `framework_method.md`, which explains the architecture and each setting.')
 passed=[N[g] for g in G if a['final'][g]['point_verdict']=='PASS']
 failed=[N[g] for g in G if a['final'][g]['point_verdict']=='FAIL']
 unresolved=[N[g] for g in G if a['final'][g]['point_verdict']=='UNASSESSABLE_EM']
 add('## Decision')
 add('The general cross-dataset objective is **'+('met at the point-estimate level on these samples' if a['objective_achieved_on_all_groups'] else 'not achieved by the frozen capsule framework')+'**. A useful framework must preserve quality as well as reduce query work. We did not retune the system after seeing the final answers.')
 add('Point-estimate passes: '+(', '.join(passed) or 'none')+'. Failures: '+(', '.join(failed) or 'none')+'. Zero-baseline EM unresolved: '+(', '.join(unresolved) or 'none')+'. Each dataset remains a separate decision; there is no pooled average hiding a failure.')
 add('These results compare the corrected repository dense-plus-graph baseline. The baseline is not a validated reproduction of a published GRAG implementation or Microsoft GraphRAG. Therefore this is evidence about the repository comparator, not a claim that the method beats canonical GRAG. A canonical comparison remains outstanding.')
 add('## Reading guide: the terms in plain language')
 add('Your target is to keep at least 80% of the baseline quality while answering faster and doing less query work. If the baseline gets 50% accuracy, keeping 80% of it means reaching at least 40% accuracy. A retention result above 100% means the framework scored better than the baseline; it is not an absolute accuracy above 100%.')
 add(table(['Term','Simple meaning'],[
 ['Baseline / framework','Baseline is the corrected existing repository system. Framework is the reusable capsule method being evaluated.'],
 ['Exact match (EM)','An answer is entirely correct or it is not. For MetaQA, every required answer must be present with no extras.'],
 ['F1','A 0-100 quality score that rewards correct content and penalizes missing or wrong content. MetaQA compares answer entities; document QA compares answer words, so partial wording overlap can earn points.'],
 ['Relative retention','How much baseline quality remains: framework score divided by baseline score. The target is at least 80%. A zero baseline makes the ratio undefined.'],
 ['Evidence recall','The fraction of annotated supporting facts present in the text/facts actually given to the model. It measures evidence availability, not whether the final answer is correct.'],
 ['MRR','How early the first relevant evidence appears. First place scores 1; second place scores 1/2. A high average does not prove that every fact needed for a multi-step answer was found.'],
 ['Latency','The time you wait for one response. Total latency includes finding evidence and generating the answer.'],
 ['Retrieval / generation','Retrieval finds useful facts or text. Generation is the language model writing an answer from that evidence.'],
 ['Mean / p50 / p95','Mean is the average wait. p50 is the middle wait. p95 is the time by which about 95 out of 100 requests finish; it reveals slower-tail requests.'],
 ['Speedup','Baseline time divided by framework time. A 2x speedup means roughly half the waiting time; 1x means no change.'],
 ['Compute','The amount of machine work. This study measures some useful indicators; it does not count every CPU/GPU operation or electricity use.'],
 ['CPU core-seconds','Total processor work across cores. Two cores busy for one second consume about two core-seconds, even though only one second passes.'],
 ['Model-service time','Time the embedding/answer backend reports spending on model evaluation. It is a work indicator, not a direct GPU operation or energy measurement.'],
 ['Tokens / context','Tokens are small pieces of text the model reads or writes. Context here means the retrieved evidence supplied to it. Shorter context can reduce cost but can also omit needed facts.'],
 ['Scoring MACs / M MACs','Counted multiply-and-add operations in selected vector comparisons; M means million. This is only part of query work, not total model FLOPs.'],
 ['FLOPs / GPU','FLOPs count arithmetic operations; the GPU is the parallel processor running model inference. Actual full GPU FLOPs and energy were not measured here.'],
 ['95% interval','A range estimated by repeatedly resampling the questions. It shows question-sample uncertainty, not a 95% chance that an answer is correct. It does not cover every machine/model variation.'],
 ['Percentage points (pp)','An absolute score difference. Moving from 20% to 30% is +10 percentage points, or a 50% relative improvement.'],
 ['Ablation / control','Repeat the comparison with a component removed or changed, to see what it contributes. These controls use 20 questions each.'],
 ['Offline indexing / query time','Indexing prepares searchable structures before questions arrive. Query time is the work done after a question arrives; online here does not mean internet access.'],
 ['Warm / cold / cache','Warm means the model is already loaded. Cold includes loading/startup. A cache reuses earlier work; only offline corpus embeddings are reused in this study, not saved query answers.'],
 ['RAM pressure','Too little free working memory. The machine can slow down or move data to disk, so these timings need an isolated-machine repeat.']]))
 add('The method terms are also simple: a graph stores entities connected by facts; a capsule is a small reusable bundle of those facts. A seed is the entity named in a question, an anchor is a capsule center, a hub is an entity with many links, and a portal preserves a fact crossing capsule boundaries. One hop is one fact/link; actor -> movie -> director is two hops. Multi-hop means two or more links, not more than three.')
 add('Semantic retrieval compares meaning through numeric text representations, called embeddings, rather than requiring exact words. Dense retrieval searches these representations for source chunks. The planner predicts which relationship steps to follow. R-GCN is a graph neural encoder that learns relationship patterns and can rank similar graph neighborhoods; it does not directly answer questions. A budget is a cap on search work or evidence text. The method guide explains every chosen cap and why it exists.')
 add('## 1. Checks and validation performed')
 add('1. Audited graph expansion, missing-name handling, empty entity matching, semantic switches, source ranking and capsule coverage. The baseline now retains edges among already-retained nodes even after its node budget is full. Missing display names fall back to IDs; stopword-only entity queries do not gain an exact-match bonus.\n2. Gave both systems readable source identity and the same metadata-aware evidence ranker. Optimized hybrid fusion uses true query/chunk cosine; capsule scores are not passed off as dense similarity.\n3. Added a shared generic profile, a truthful semantics-off switch, exact source/model fingerprints, and measured host CPU counters. Primary planner and R-GCN artifacts are absent.\n4. Ran the functional suite before final timing: **84 passed**. No tests or other experiments ran concurrently with the timed benchmark.\n5. Verified all final sample IDs and normalized question texts: 100 unique questions per group, disjoint from development and the previous v7 questions. Verified paired cases use identical IDs; ablation IDs are subsets of their final group.\n6. Checked corpus availability of annotated evidence text, graph node/fact coverage, query-cache policy, memory flags, suspend telemetry, output limits and process-counter stability.\n7. Ran development, final testing and ablations serially. Each job finished before the next began. All raw records are retained.')
 add('A first development attempt encountered a 314-second embedding-call wall stall under memory pressure. It was allowed to finish and archived in `reports/framework_v8_memory_pressure`; its timings were excluded. The revised development screen used a shared LLM prefill batch of 128 instead of 1,024, process-local sleep prevention, memory/suspend telemetry, a shared metadata-aware source ranker, and one additional source-recall profile. Both systems received the same runtime settings. No test-set tuning was used.')
 add('## 2. Study design and the 80% requirement')
 add('Retention = framework accuracy / baseline accuracy. For example, baseline 50% requires framework at least 40%. This report checks exact match and F1 separately and calls a point pass only when both retain at least 80%, total mean query latency is lower, host CPU core-seconds are lower, and the model-service proxy is lower. These compute proxies are operational measurements, not proof of fewer GPU FLOPs or less energy. A zero baseline EM is unassessable, not an automatic success.')
 add('The primary run has **500 fresh questions and 1,000 generated answers**: 100 questions in each of five groups. MetaQA uses official test questions and one shared full KB; MultiHop-RAG uses a deterministic held-out question partition and all 609 articles; 2Wiki uses official validation questions and a fixed corpus drawn from 200 context rows. The corpus size was fixed independently of the 100 evaluated questions. Two systems answer the same questions in rotating order, one request at a time. Query and answer caching are disabled; corpus embeddings are reused offline. Model runners and retrieval paths are warmed before timing.')
 add('The same generator is used in every primary case: `qwen2:1.5b`, temperature 0, seed 42, model context 8,192 tokens, output limit 512, prefill batch 128. Embeddings are `nomic-embed-text`; GPU offload is requested for both models. Graph traversal and exact NumPy vector scoring run on CPU with four BLAS/driver threads. Warm local-service timings include uncached query embedding, retrieval and generation; they exclude offline indexing and external network or queueing. Automatic model prefix/KV reuse can still occur inside the warmed Ollama runner; rotating first-system order limits a fixed ordering advantage.')
 rows=[]
 for g in G:
  idx=a['index'][g]['framework_index'];c=idx['report']['details']['capsule_build']
  rows.append([N[g],100,audit[g]['corpus_documents'],idx['nodes'],idx['edges'],idx['report']['capsules'],pct(audit[g]['gold_text_coverage_proxy'])])
 add(table(['Group','Questions','Source docs','Graph nodes','Graph edges','Capsules','Gold-text coverage proxy'],rows))
 add('The three MetaQA rows reuse the same KB and index, not three independently built corpora. Gold-text coverage checks whether annotation/answer text is literally available after normalization; it is not a semantic proof or a retrieval score. One MetaQA 1-hop answer string is not literally found; all document evidence strings are present. No samples were removed for this. 2Wiki is a bounded article-pool experiment, not full-Wikipedia open retrieval. MetaQA has bracketed entity mentions and typed facts; document corpora rely on a simple English capitalized-phrase extractor.')
 add('### What was frozen')
 add('The primary profile is the same for every corpus: semantic capsule and relation routing on, planner off, R-GCN off, direct full-graph seed search off, eight selected capsules, 200 path candidates, three-edge maximum paths, 12 final paths, one-hop/600-node seed expansion, 24 dense document candidates, eight final snippets, and 6,000 context characters. Baseline context is 12,000 characters. The smaller budget is an optimization variable, not a claim of equal evidence input. The equal-budget baseline ablation tests this confound. Native baseline presets use depth three/1,200 graph nodes; document baseline presets use depth two/120 nodes. The optimized profile does not change depth or budgets by benchmark hop label. Use general_framework_config() or benchmark_framework.py for this primary profile; legacy dataset-preset CLIs and the UI retain their separate optional settings.')
 add('Four generic candidates were screened on only 12 development questions per group. Selected profile: `'+sel['selected']+'`. Selection prioritized development groups meeting accuracy and query-cost criteria, then quality groups and lower mean cost ratios. No candidate passed development document accuracy everywhere. The screen is small and may make a noisy choice; this study does not establish a universal optimum. Full development comparisons and the frozen source fingerprint are in `selection.json`.')
 development_wiki=j(R/'dev/2wiki/compute_summary.json')[sel['selected']]['token_f1']
 add('On 2Wiki the selected profile had '+pct(development_wiki)+' development F1 on 12 questions and '+pct(a['final']['2wiki']['metrics']['token_f1']['framework'])+' final F1 on 100. Both the question split and fixed corpus pool changed; this is a failure to generalize, not an isolated estimate of either factor.')
 add('## 3. Final answer accuracy')
 rows=[]
 for g in G:
  x=a['final'][g];m=x['metrics'];e=m['exact_match'];f=m[x['f1_metric']]
  rows.append([N[g],pct(e['baseline'])+' / '+pct(e['framework']),pct(e['ratio']),pct(f['baseline'])+' / '+pct(f['framework']),pct(f['ratio']),{'PASS':'Pass','FAIL':'Fail','UNASSESSABLE_EM':'F1 pass; EM undefined'}[x['point_verdict']]])
 add(table(['Group','Baseline / framework EM','EM retained','Baseline / framework F1','F1 retained','Joint point verdict'],rows))
 add('MetaQA exact match requires the complete predicted answer set to equal the gold set. MetaQA F1 is answer-set F1, rewarding correct entities while penalizing extras and omissions. Document EM and token F1 use normalized generated answer values. Boolean and insufficient-information cases remain in document scoring. These are local scorer results, not claimed official leaderboard numbers.')
 add('High relative retention must be read beside the absolute scores. In particular, a tiny native-graph baseline EM makes large relative gains easy to obtain. This is not equivalent to achieving 80% absolute QA accuracy.')
 add('### Paired uncertainty')
 rows=[]
 for g in G:
  x=a['final'][g];m=x['metrics'];e=m['exact_match'];f=m[x['f1_metric']]
  rows.append([N[g],interval(e['ratio_ci95'],100),interval(f['ratio_ci95'],100),interval(f['margin_ci95'],100),{'POINT_PASS_RAM_LIMITED':'Pass; RAM limited','UNASSESSABLE_EM':'EM undefined','FAIL':'Fail','POINT_PASS_UNCERTAIN':'Pass uncertain','SUPPORTED_BY_PAIRED_95PCT_CI':'Sampling CI supports pass'}[x['uncertainty_verdict']]])
 add(table(['Group','EM retention 95% interval (%)','F1 retention 95% interval (%)','F1 minus 0.8 x baseline (pp)','Assessment'],rows))
 add('Intervals use 10,000 paired question resamples with fixed seed 2026. The accuracy margin avoids dividing by a very small baseline. Ratio intervals omit bootstrap draws whose baseline is zero; the valid-draw fraction is saved in `analysis.json`. A zero observed baseline remains undefined. Intervals describe question-sampling uncertainty, not run-to-run thermal, model or machine variability. They are unadjusted for multiple comparisons. Point passes with intervals crossing a requirement remain uncertain.')
 add('## 4. Latency: total responses and retrieval separately')
 rows=[]
 for g in G:
  x=a['final'][g];m=x['metrics'];l=m['latency_seconds'];b=x['baseline_latency_quantiles'];o=x['framework_latency_quantiles']
  rows.append([N[g],f"{l['baseline']:.3f} / {l['framework']:.3f}",f"{b['50']:.3f} / {o['50']:.3f}",f"{b['95']:.3f} / {o['95']:.3f}",f"{l['speedup']:.2f}x",interval(l['speedup_ci95'])])
 add(table(['Group','Mean B / F (s)','p50 B / F (s)','p95 B / F (s)','Mean speedup','95% interval'],rows))
 add('B means baseline; F means framework. Speedup is baseline mean / framework mean; above 1 is faster. Percentiles use linear interpolation over raw per-query timings. No latency outliers are silently removed.')
 rows=[]
 for g in G:
  m=a['final'][g]['metrics'];r=m['retrieval_seconds'];v=m['generation_seconds'];p=m['prompt_tokens'];o=m['output_tokens']
  rows.append([N[g],f"{r['baseline']*1000:.1f} / {r['framework']*1000:.1f}",f"{v['baseline']:.3f} / {v['framework']:.3f}",f"{p['baseline']:.0f} / {p['framework']:.0f}",f"{o['baseline']:.0f} / {o['framework']:.0f}"])
 add(table(['Group','Retrieval B / F (ms)','Generation B / F (s)','Prompt tokens B / F','Output tokens B / F'],rows))
 add('Total-response speedup is not retrieval speedup. Less input and shorter output can dominate the total. On native input, avoiding a dense scan of 134,741 textual fact vectors is another material difference. On documents, dense retrieval remains and capsule scoring adds work. A quickly generated wrong or empty answer is not an accuracy-preserving optimization.')
 add('For 2Wiki, mean retrieval itself was 61.5 ms for the baseline and 63.7 ms for the framework. The faster total response therefore does not establish a retrieval speedup. On both document corpora the framework performed more estimated vector-scoring arithmetic; most savings came from generator input/output work.')
 add('## 5. Query compute')
 rows=[]
 for g in G:
  m=a['final'][g]['metrics'];c=m['cpu_core_seconds'];v=m['model_service_seconds'];w=m['scoring_macs']
  rows.append([N[g],f"{c['baseline']:.3f} / {c['framework']:.3f}",f"{c['reduction_pct']:.1f}%",f"{v['baseline']:.3f} / {v['framework']:.3f}",f"{v['reduction_pct']:.1f}%",f"{w['baseline']/1e6:.2f} / {w['framework']/1e6:.2f}"])
 add(table(['Group','Host CPU B / F (core-s)','CPU reduction','Model service B / F (s)','Service reduction','Scoring B / F (M MACs)'],rows))
 add('Host CPU counts user+system process time for the Python driver and local Ollama process tree, including model runners. One CPU core-second means one core busy for one second; it can exceed wall time with parallel work. Timer resolution is coarse for short requests. Model service is embedding service duration excluding load plus LLM prompt-evaluation and token-evaluation duration. It is a backend-work proxy, not direct GPU kernel time. The MAC estimate counts dense-vector and capsule-text dot products only; it omits normalization, relation/structural similarity, graph operations, sorting, model inference and memory traffic. It is not a total-FLOPs counter. Full GPU FLOPs, energy, cold-load latency, concurrency throughput and deployment cost were not measured. The final model-residency snapshot reported both models fully resident in VRAM in the reported size_vram/size fields; this verifies residency at that snapshot, not per-query GPU utilization.')
 add('## 6. What planner, semantics, R-GCN and capsules contribute')
 add('These are fresh serial measurements on **20-question subsets**, not replacements for the 100-question primary results. Every ablation retains the same generator and output contract. Small samples and numerous comparisons make causal conclusions provisional. Removing capsule signals changes selected evidence and therefore generation work as well as retrieval time.')
 for g in ['metaqa_3hop','multihop_rag','2wiki']:
  add('### '+N[g]+' component controls')
  results=a['ablations'][g]['vs_baseline'];rows=[]
  # The reference baseline is embedded in every paired comparison.
  reference=results['framework']['metrics'];fk=results['framework']['f1_metric']
  rows.append(['baseline',pct(reference['exact_match']['baseline']),pct(reference[fk]['baseline']),num(reference['latency_seconds']['baseline']),num(reference['retrieval_seconds']['baseline']*1000),num(reference['cpu_core_seconds']['baseline']),num(reference['model_service_seconds']['baseline'])])
  for name,x in results.items():
   m=x['metrics'];rows.append([name,pct(m['exact_match']['framework']),pct(m[x['f1_metric']]['framework']),num(m['latency_seconds']['framework']),num(m['retrieval_seconds']['framework']*1000),num(m['cpu_core_seconds']['framework']),num(m['model_service_seconds']['framework'])])
  add(table(['Case','EM','F1','Total s','Retrieve ms','CPU core-s','Model s'],rows))
 add('`baseline_matched_budget` changes only baseline context from 12,000 to 6,000 characters. `without_graph_semantics` removes capsule and relation-label embedding signals; document dense embeddings stay on. `legacy_source_fusion` swaps the shared hybrid reranker for reciprocal-rank fusion. `dense_only` removes document capsule candidates while keeping the same dense fallback, reranker and evidence budget. `capsule_only` removes native boundary expansion. `direct_graph_search` removes capsule candidates and searches the original graph directly. `planner_enabled` adds the existing MetaQA-trained relation/direction planner; it can follow full-KB plan facts, so its effect includes that search-policy change. `rgcn_enabled` loads fingerprint-compatible trained structural capsule vectors and uses centroid similarity in routing; it is measured only on the matching native graph.')
 rows=[]
 for g in ['metaqa_3hop','multihop_rag','2wiki']:
  for name,x in a['ablations'][g]['vs_framework'].items():
   if name in {'baseline','baseline_matched_budget','without_graph_semantics','planner_enabled','rgcn_enabled','dense_only','capsule_only','direct_graph_search','legacy_source_fusion'}:
    m=x['metrics'];rows.append([N[g],name,f"{100*m[x['f1_metric']]['difference']:+.1f}",f"{m['latency_seconds']['difference']:+.3f}",interval(m[x['f1_metric']]['difference_ci95'],100)])
 add(table(['Group','Case vs framework','F1 change (pp)','Total change (s)','F1 change 95% interval (pp)'],rows))
 if a.get('planner_symbolic_diagnostic'):
  q=a['planner_symbolic_diagnostic'];add('Separate planner endpoint diagnostic: '+pct(q['answer_set_em'])+' complete-set EM and '+pct(q['answer_set_f1'])+' set F1 on the same '+str(q['n'])+' native questions. This executes all predicted-plan endpoints and does not ask the common LLM to infer answers from a limited context. It is a different answer protocol, not primary framework accuracy. No symbolic end-to-end speedup is claimed from this diagnostic.')
 add('### What the controls say in plain language')
 native=a['ablations']['metaqa_3hop']['vs_framework']
 for name,label in [('planner_enabled','The learned native planner'),('rgcn_enabled','R-GCN structural reranking'),('without_graph_semantics','Removing capsule/relation semantics'),('capsule_only','Removing native boundary expansion'),('direct_graph_search','Using the original graph without capsule candidates')]:
  x=native[name];m=x['metrics'];f=m[x['f1_metric']]
  add(label+' changed set F1 from '+pct(f['baseline'])+' to '+pct(f['framework'])+' ('+f"{100*f['difference']:+.1f}"+' percentage points; paired 95% difference interval '+interval(f['difference_ci95'],100)+').')
 null=native['legacy_source_fusion']
 add('The native legacy-fusion case is a no-op for source text because this input has no source snippets. It produced identical contexts on '+str(null['identical_context_questions'])+'/20 questions and identical answer strings on '+str(null['identical_answer_questions'])+'/20, yet its measured mean response latency changed by '+f"{null['metrics']['latency_seconds']['difference']:+.3f}"+' seconds. This is a useful warning about warmed model prefix reuse and run noise. Ablation latency differences are descriptive and must not automatically be credited to an algorithmic speed gain. Rotating the first case does not remove every predecessor/cache effect in a multi-case sequence.')
 for g in ['multihop_rag','2wiki']:
  controls=a['ablations'][g]['vs_baseline'];d=controls['dense_only'];b=controls['baseline_matched_budget'];f=d['f1_metric']
  add(N[g]+': dense-only F1 was '+pct(d['metrics'][f]['framework'])+'; the capsule framework on that same subset was '+pct(controls['framework']['metrics'][f]['framework'])+'. The 6,000-character baseline retained '+pct(b['metrics'][f]['ratio'])+' of its 12,000-character baseline F1. These controls distinguish capsule contribution from prompt-budget effects; they are 20-question diagnostics, not validated replacement profiles.')
 add('## 7. Evidence quality and failure analysis')
 rows=[]
 for g in G:
  x=a['final'][g];b=x['baseline_diagnostics'];o=x['framework_diagnostics'];t=x['exact_match_transitions']
  rows.append([N[g],f"{b['mean_context_chars']:.0f} / {o['mean_context_chars']:.0f}",pct(b['evidence_recall'])+' / '+pct(o['evidence_recall']),f"{b['evidence_mrr']:.3f} / {o['evidence_mrr']:.3f}",f"{b['output_limit_hits']} / {o['output_limit_hits']}",f"{t['baseline_only_correct']} / {t['framework_only_correct']}"])
 add(table(['Group','Context chars B / F','Evidence recall B / F','Evidence MRR B / F','Output-limit hits B / F','B-only / F-only correct'],rows))
 add('MetaQA evidence recall uses answer-endpoint proxies and separately scored directed support; it is not interchangeable with annotated document supporting-fact recall. Document evidence recall requires the annotated fact/sentence text in rendered source units. Output-limit hits are retained as generated, not repaired using gold answers. Frequent baseline truncation can depress baseline exact match and inflate relative improvements. A stronger generator, better baseline prompting or different output cap could change the ranking and must be tested symmetrically in a new study.')
 add('### Document question types')
 rows=[]
 for g in ['multihop_rag','2wiki']:
  for label,v in a['strata'][g].items():
   b=v['baseline'];o=v['framework'];rows.append([N[g],label,b['n'],pct(b['em'])+' / '+pct(o['em']),pct(b['f1'])+' / '+pct(o['f1'])])
 add(table(['Group','Question type','n','EM B / F','F1 B / F'],rows))
 add('Full native relation-pattern strata are retained in `analysis.json`; small type counts do not support broad claims about any relation family.')
 for g in ['multihop_rag','2wiki']:
  examples=a['final'][g]['baseline_correct_framework_wrong_examples']
  if examples:
   add('### '+N[g]+' examples where the baseline was correct')
   for e in examples[:2]:
    add('- Question: '+clean(e['question'])+'\n  Gold: '+clean(e['gold'])+'. Baseline: '+clean(e['baseline_answer'])+'. Framework: '+clean(e['framework_answer'])+'. Rendered evidence recall B/F: '+pct(e['baseline_evidence_recall'])+' / '+pct(e['framework_evidence_recall'])+'.')
 add('On 2Wiki, rendered supporting-evidence recall was slightly higher for the framework (74.0% versus 73.2%) even though answer F1 was much lower. Lower aggregate evidence recall alone cannot explain that regression; evidence presentation, distractors and generation need investigation. This is a diagnosis to test, not a proven single cause. Interpretation must follow the controls: weaker evidence recall points to candidate selection/ranking or budget loss; similar evidence with different answers points toward evidence ordering or generation. Simple co-occurrence capsules do not encode the temporal, comparative or directed relations a question may require. The native planner supplies a learned relation sequence that the generic path lacks. A structure-reconstruction R-GCN objective is not itself an answer-relevance objective. Semantic embeddings being active does not guarantee better answer selection.')
 add('## 8. Offline cost and storage coverage')
 rows=[]
 for g in ['metaqa_1hop','multihop_rag','2wiki']:
  idx=a['index'][g];b=idx['baseline'];o=idx['framework_index'];c=o['report']['details']['capsule_build']
  rows.append([N[g].replace(' 1-hop',' shared KB'),f"{b['seconds']:.2f} / {o['seconds']:.2f}",str(b['fresh_embeddings'])+' / '+str(o['fresh_embeddings']),pct(c['node_coverage_rate']),pct(c['edge_coverage_rate']),pct(c['edge_coverage_with_portals'])])
 add(table(['Corpus','Index preparation B / F (s)','Fresh vectors B / F','Node coverage','Capsule fact coverage','With portals'],rows))
 add('These times cover `index_dataset_bundle` with content-addressed corpus-vector caches and may mix fresh and cached vectors. Baseline persistent cache loading happens during construction and is not fully represented by that timer. The first system can populate embeddings reused by the second. Therefore these numbers document observed setup, not a fair cold-build comparison. They cannot justify an amortized query-count break-even claim. Full process RAM and total index disk size are not measured here. Capsules may duplicate facts; 100% stored coverage through portals does not mean 100% query evidence recall.')
 add('## 9. Resource and protocol health')
 rows=[]
 for g in G:
  x=a['final'][g];b=x['baseline_diagnostics'];o=x['framework_diagnostics']
  rows.append([N[g],f"{b['low_memory_queries']} / {o['low_memory_queries']}",f"{b['min_available_ram_mib']:.0f} / {o['min_available_ram_mib']:.0f}",f"{b['max_suspend_seconds']:.3f} / {o['max_suspend_seconds']:.3f}",f"{b['unstable_cpu_counters']} / {o['unstable_cpu_counters']}",f"{b['new_process_queries']} / {o['new_process_queries']}"])
 add(table(['Group','Low-RAM queries B / F','Minimum free MiB B / F','Max suspend s B / F','Unstable CPU B / F','New runner queries B / F'],rows))
 add('Low RAM means less than 768 MiB available before or after a query. Such queries are flagged and remain in the analysis. The host is a shared laptop. Both indexes coexist in one paired driver; separate single-system deployment can have different memory headroom. Memory pressure, paging and thermal behavior can affect latency despite paired rotating order. If flags are present, deployment latency claims need an isolated-machine repeat; no outlier deletion or claim of stable production p95 is warranted. CPU counters and backend model times provide additional checks but do not eliminate machine effects.')
 add('### Repeatability check using the repeated reference cases')
 rows=[]
 for g in ['metaqa_3hop','multihop_rag','2wiki']:
  for name,x in a['repeatability'][g].items():
   f=x['metrics'][x['f1_metric']]
   rows.append([N[g],name,pct(f['baseline'])+' / '+pct(f['framework']),str(x['identical_context_questions'])+'/20',str(x['identical_answer_value_questions'])+'/20',str(x['identical_metric_questions'])+'/20'])
 add(table(['Group','Case','Original subset / repeat F1','Identical contexts','Same answer values','Same EM/F1'],rows))
 add('This reuses the baseline/framework cases already repeated in the ablation run; no extra experiment was launched. The original-column scores are for those exact 20 IDs, not all 100 final questions. Nonidentical outputs under temperature 0 and seed 42 show why a seed alone does not prove service-level determinism. Query embedding, evidence ranking and generation state can vary; identical contexts with different parsed answers isolate generation variability. The primary report retains its original 100-question answers. Bootstrap question intervals do not include this run-to-run component. Large document-quality regressions remain the observed result; precise small ablation differences should not be overinterpreted.')
 add('## 10. What can be claimed, and what should happen next')
 add('The study establishes the measured per-dataset trade-offs for a frozen planner-free implementation under one shared protocol. It does not establish general success across corpora, canonical GRAG superiority, full-Wikipedia retrieval, GPU energy savings, or production throughput. The exact-match and F1 tables decide the 80% criterion; faster wrong answers do not satisfy it.')
 add('The practical next candidate should be chosen from the component evidence, especially the equal-budget baseline and dense-only document control. If those simpler controls match or exceed capsule quality, retain the simpler path until capsules demonstrate incremental value. Improving generic relation extraction, source diversity and question-conditioned evidence ranking is a more defensible next experiment than enabling a MetaQA-trained planner everywhere. Use a new development split and freeze before another held-out test; do not tune against these final labels. A canonical GRAG reproduction and repeated isolated-hardware measurements are necessary before a publishable cross-system optimization claim.')
 add('## 11. Reproduction and artifacts')
 add('Worktree: `D:/Coding/S7/grag-semantic-fix`, branch `fix/semantic-pathway`. Changes are uncommitted for review. The original checkout was not modified. The experiment does not require retraining a planner or R-GCN for the primary profile. Local dataset files and the two Ollama models are required. All phases run serially; wait for completion before the next command. Preserve the archived result directory before reproducing into the same path.')
 add('```powershell\nconda run -n torch-gpu python -m pytest -q\nconda run --no-capture-output -n torch-gpu python -u scripts/benchmark_framework.py --phase dev\nconda run -n torch-gpu python scripts/audit_framework_sampling.py\nconda run --no-capture-output -n torch-gpu python -u scripts/benchmark_framework.py --phase final\nconda run --no-capture-output -n torch-gpu python -u scripts/benchmark_framework.py --phase ablations\nconda run -n torch-gpu python scripts/analyze_framework.py\nconda run -n torch-gpu python scripts/report_framework.py\nconda run -n torch-gpu python scripts/export_framework_report.py\n```')
 add('The source was frozen as `'+a['source_fingerprint']+'`. Runner SHA-256, model digests, GPU, package versions, full case configurations and corpus/sample fingerprints are recorded in each `run_config.json` and the phase protocol files. The final and ablation runner source is archived as `reports/framework_v8/benchmark_runner.py`.')
 add('- `reports/framework_v8/analysis.json`: paired effects, bootstrap intervals, question-type strata, errors and health checks.\n- `selection.json`: development-only profile selection.\n- `sampling_audit.json`: disjointness and evidence-availability checks.\n- `final/<group>/`: raw contexts/answers, scored query CSV, compute summary, checkpoints and run configuration.\n- `ablations/<group>/`: the same artifacts for component controls.\n- `framework_method.md`: architecture, generic behavior, settings and cost model.\n- `reports/framework_v8_memory_pressure/`: quarantined initial development attempt; excluded from headline results.')
 text='\n'.join(s)
 (ROOT/'docs/framework_final_report.md').write_text(text,encoding='utf8')
 print('Wrote docs/framework_final_report.md')
if __name__=='__main__':main()