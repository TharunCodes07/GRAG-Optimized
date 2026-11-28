"""Compact sealed-V1 experiment report from completed local measurements."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/cache/laya_mixed'
DOC=ROOT/'docs'


def read(p):return json.loads(p.read_text(encoding='utf8'))
def pct(x):return 'undefined' if x is None else f'{100*x:.1f}%'
def rel(x,b):return x/b if b else None


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    config=read(OUT/'config.json');selected=read(OUT/'selected.json');curve=read(OUT/'curve.json')
    with (OUT/'base/model.safetensors').open('rb') as f:base_hash=hashlib.file_digest(f,'sha256').hexdigest()
    data=dict(config=config,selected=selected,curve=curve,qa={},shortcut_audit=read(OUT/'shortcut_audit.json'),base_sha256=base_hash,
        final_cleanup=read(OUT/'final_cleanup.json'))
    rows=[];work=[];ceilings=[];comparisons=[]
    for dataset in ('metaqa','2wiki','multihop_rag'):
        result=read(OUT/'qa'/dataset/'summary.json');frozen=read(OUT/'qa'/dataset/'frozen_cases.json')
        if dataset=='metaqa':
            # All MetaQA questions have support labels. Empty candidate pools
            # are retrieval failures, never missing-label exclusions.
            for o in result['oracle']:
                if o['complete_support_available'] is None:
                    o.update(complete_support_available=False,best_support_recall=0.,chosen_support_recall=0.)
        data['qa'][dataset]=dict(summary=result,frozen_cases=frozen,protocol=read(OUT/'qa'/dataset/'protocol.json'))
        for group,conditions in result['groups'].items():
            base=conditions['baseline'];f1key='answer_set_f1' if dataset=='metaqa' else 'token_f1'
            for name,m in conditions.items():
                re=rel(m['exact_match'],base['exact_match']);rf=rel(m[f1key],base[f1key])
                rows.append(f"| {group} | {name} | {m['queries']} | {pct(m['exact_match'])} | {pct(m[f1key])} | {pct(re)} / {pct(rf)} |")
                work.append(f"| {group} | {name} | {m['total_mean_seconds']:.3f} / {m['latency_p50_seconds']:.3f} / {m['latency_p95_seconds']:.3f} | {m['mean_prompt_tokens']:.0f} / {m['mean_output_tokens']:.0f} | {m['cpu_core_seconds']:.3f} / {m['mean_combined_model_time_proxy_seconds']:.3f} | {m['minimum_free_host_mib']:.0f} |")
                if name!='baseline':
                    ids=set(frozen['sample_ids'][group]);oo=[o for o in result['oracle'] if o['system']==name and o['sample_id'] in ids]
                    known=[o for o in oo if o['complete_support_available'] is not None]
                    complete=sum(o['complete_support_available'] for o in known)/len(known) if known else None
                    ceilings.append(f"| {group} | {name} | {pct(complete)} ({len(known)} labelled) | {m['selector_abstentions']} | {m['selector_calls']} |")
            full=conditions['full_laya'];caps=conditions['capsule_laya']
            comparisons.append(f"- {group}: Full→Caps EM {pct(full['exact_match'])}→{pct(caps['exact_match'])}; F1 {pct(full[f1key])}→{pct(caps[f1key])}; mean time {full['total_mean_seconds']:.3f}→{caps['total_mean_seconds']:.3f}s.")
    write=DOC/'laya_mixed_metrics.json';write.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    fig,axes=plt.subplots(1,2,figsize=(10,3.6))
    updates=[0]+[h['updates'] for h in curve['history']]
    for source in ('metaqa','2wiki','multihop_rag'):
        vals=[curve['initial']['sources'][source]]+[h['validation']['sources'][source] for h in curve['history']]
        axes[0].plot(updates,[v['loss'] for v in vals],marker='o',label=source)
        axes[1].plot(updates,[100*v['accuracy'] for v in vals],marker='o',label=source)
    axes[0].set_ylabel('Soft-label CE');axes[1].set_ylabel('Valid-choice accuracy (%)')
    for ax in axes:ax.set_xlabel('Optimizer updates');ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(DOC/'laya_mixed_curves.png',dpi=150);plt.close(fig)
    learn=[]
    for s,m in selected['full_validation']['sources'].items():
        initial=curve['initial']['sources'][s];best=selected['selected']['validation']['sources'][s]
        learn.append(f"| {s} | {initial['n']} | {pct(initial['accuracy'])} | {pct(best['accuracy'])} | {m['n']} | {pct(m['accuracy'])} | {m['loss']:.3f} |")
    report=f'''# Mixed Laya V1: measured training and matched QA

All three dataset families completed. The near-perfect choice validation is **not persuasive evidence of reasoning**: a question/evidence-blind passage-reference-frequency rule reaches 100% on document validation and 91.8% on MetaQA. The curriculum has a strong candidate-construction shortcut. These small held-out answer tests therefore determine the practical result. The quality target is at least 80% relative baseline EM **and** F1, with zero denominators undefined.

**Verdict: BACK OFF from adopting this selector. The all-source objective failed.** Full+Laya retained only 33.2% of baseline F1 on 2Wiki and 53.5% on MultiHop. Caps+Laya retained 67.2% / 90.6% F1, but EM retention was 33.3% / 77.8%, below 80% on both. MetaQA beat the weak common-generator baseline, yet Laya lost substantial two-/three-hop F1 against the matched no-selector evidence control. Better source candidates account for much of the native gain. Choice learning did not establish useful general evidence selection.

## Training

Fresh pinned pretrained base {config['base_revision']}; SDK 0.5.6 source {config['sdk_revision']}. Rank-8 reader adapters plus decision head; BF16 reader/autocast, FP32 trainables; no new integer quantization. All 19,093 TRAIN records used, no filtering; full 2,085 validation records assessed at the selected checkpoint. Per-record 128–2048 budgets and head256 preserve complete state/options. Source-weighted soft CE, shuffled choices and matching probability permutation; effective batch16; AdamW, clipping1, LR warmup/cosine. Config in metrics records microbatch sizes, exact hashes, source weights, IDs and epoch cap.

Executed at least {selected['updates_executed']} updates (last logged count; fewer than {selected.get('updates_executed_upper_bound',selected['updates_executed'])+1}); selected/saved update {selected['selected']['updates']}, about 1.5 dataset passes. The user stopped the active run after about 1.7 passes and requested testing; unsaved later updates were discarded. Selected checkpoint reached after {selected['seconds']/60:.1f} training/validation-loop minutes. Checkpoint SHA256 `{selected['sha256']}`; pinned base file SHA256 `{base_hash}`. Validation checkpoint selection uses the same fixed category-stratified sample (120 MetaQA,120 2Wiki,119 MultiHop); full validation is a separate fuller diagnostic, not QA. Loss includes target entropy for multiple valid bundles.

The largest-bundle rule scores only 34.5–38.4%, since construction equalizes fact counts. A stronger content-blind rule sums each option's passage-reference frequencies across choices: 100% on all 1,329 2Wiki and 119 MultiHop validation decisions; 91.8% on 637 MetaQA (92.2% expected random tie handling). It reads neither the question nor evidence text. This explains why perfect validation can coexist with weak real QA. No dataset rebuild or additional training was attempted after this diagnostic.

| Source | Curve n | Pretrained accuracy | Selected curve accuracy | Full val n | Full val accuracy | Full val CE |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(learn)}

![Learning curves](laya_mixed_curves.png)

## Fresh common-generator answers

Corrected repository dense+graph hybrid baseline; same local qwen2:1.5b, temperature0, seed42, output limit512, context8192 and evidence-only prompt in every condition. Existing generator file is Q4_0; Laya itself is floating point throughout. MetaQA uses answer-set EM/F1; document datasets use answer EM/token F1. No symbolic endpoints replace the generator. Conditions rotate per question, two retrieval/selector warmups plus generator warmup; CUDA synchronization bounds selector work. Totals include retrieval, candidate generation, packing/transfers, selection, context construction/fallback and generation. No query answer cache. Corpus: native full KB, fixed512 2Wiki validation context rows independently of question count, all609 MultiHop documents. Exact IDs/questions and corpus sizes are in compact metrics. Historical result IDs and V1 IDs/question texts are excluded.

| Group | Condition | n | EM | F1 | Relative EM / F1 vs baseline |
|---|---|---:|---:|---:|---|
{chr(10).join(rows)}

## Total query time and work

CPU and model-service seconds are labelled proxies, not total GPU FLOPs, energy or all hardware work. The combined model proxy adds synchronized Laya inference to embedding/generator reported durations. Mean prompt/output tokens are generator tokens; selector tokens/calls, dense scoring MAC estimates, memory minima, low-memory rows and CPU-counter stability are in metrics/raw rows. Smaller contexts can save generator time independently of Laya or capsules. All rows, including slow/resource-limited rows, are retained.

| Group | Condition | Total seconds mean / median / p95 | Prompt / output tokens | CPU / model proxy seconds | Min free host MiB |
|---|---|---|---|---|---:|
{chr(10).join(work)}

## Capsule effect (same trained model)

{chr(10).join(comparisons)}

Capsule choices are asserted to contain only facts/chunks from selected capsules. Full and capsule no-selector controls use exactly their corresponding candidate policy, pool, packing and first-bundle fallback. Native bundles contain full KB quotes from question-only schema walks; document bundles contain complete lexical-ranked sentences with complementary-source selection. Whole over-budget units/bundles are rejected with recorded counts; no gold support is injected. Some native proof bundles exceed the SDK's short-reference option budget and cannot be offered; this bounds realistic candidate recall.

## Candidate ceiling, scored after answering

For MetaQA this asks whether any offered bundle executes the annotated path to the complete annotated answer set with fact identity preserved. For documents it measures all annotated supporting text spans; unannotated proofs may exist. Null examples lack complete-support labels and remain in answer quality/timing; their ceiling denominator is undefined. These ceilings isolate retrieval/candidate failure from selecting the wrong available option.

Empty native candidate pools count as failed recall in all20 questions/group; they are not removed as unlabelled. Document support uses the repository's strict per-unit span-containment metric, which can undercount facts split across sentence units. Two MultiHop null questions were retained, giving18 labelled support-ceiling cases. Full native support was available in42/60 questions, but the selected bundle was complete in only18/60; capsule support was available in27/60 and selected in13/60. Thus both candidate coverage and selection fail. Native timing is especially resource-limited: free host RAM fell below768MiB in many rows, and the baseline hit the common512-token output limit often. All such rows remain in the results.

| Group | Condition | Any complete bundle | None/fallback decisions | Selector calls |
|---|---|---|---:|---:|
{chr(10).join(ceilings)}

## Limits and reproduction

The sealed curriculum deliberately supplies annotation-complete choices and has **zero supervised null questions**. Real retrieval pools differ; choice-validation gains do not prove answer-quality gains. Source balancing does not establish unseen-domain, unseen-schema or all-pattern generalization. Seen dataset domains, small samples, one seed/model/hardware and shared laptop resource variation limit inference. No repeated test-driven training or parameter search was performed. Compared with the prior experiment, training role, candidate text/policy and fresh question IDs differ; this is **not a controlled before/after improvement claim**. Within this protocol use Full vs Full-no-selector for selector contribution and Full vs Caps with the same Laya for capsule contribution.

All500 measured answers and the three focused tests completed. Final process audit found zero owned experiment processes and an empty Ollama model-residency list; the existing service was left running. Windows11, Python3.12.16, torch2.9.1+cu128, Transformers4.57.3, Laya0.5.6 and Pillow12.3.0; RTX4050 Laptop6GB, host16GB. Exact final audit timestamp and package versions are in compact metrics.

Stage pretrained base/source locally using existing pinned cached files, create a system-site-packages venv, install the local SDK with `pip install --no-deps --no-build-isolation artifacts/cache/laya_mixed/source`. Reproduce the selected training point with `python scripts/laya_mixed_train.py --epochs 6 --max-updates 1800` (or `--resume` after a saved checkpoint). Original run was stopped on user request; `--finalize` assessed its saved best without optimizer updates. Run `python scripts/run_laya_mixed_qa.py` for all three sources sequentially, then `python scripts/report_laya_mixed.py`; `python scripts/laya_mixed_shortcuts.py` reproduces the cheap validation-only shortcut diagnostic. Three focused tests: `python -m pytest tests/test_laya_mixed.py`. All new weights/env/raw reports remain ignored under this checkout. Production defaults and original checkpoints are untouched.
'''
    (DOC/'laya_mixed_report.md').write_text(report,encoding='utf8')
    # Compact inline chart; the PNG above remains an exportable artifact.
    bars=[]
    for ds,r in data['qa'].items():
        for group,conds in r['summary']['groups'].items():
            key='answer_set_f1' if ds=='metaqa' else 'token_f1'
            for name in ('baseline','full_no_selector','full_laya','capsule_laya'):
                val=100*conds[name][key]
                bars.append(f'<div>{group} · {name}: {val:.1f}%<div style="height:8px;width:{val}%;background:var(--chart-1);margin:4px 0 12px"></div></div>')
    (DOC/'laya_mixed_comparison.html').write_text('<!doctype html><html><body><div style="font:13px var(--font-sans)"><b>Matched held-out answer F1</b><p>20 questions/group; MetaQA set F1, documents token F1.</p>'+''.join(bars)+'</div></body></html>',encoding='utf8')
    print(str(DOC/'laya_mixed_report.md'))


if __name__=='__main__':main()
