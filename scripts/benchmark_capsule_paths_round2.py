"""Isolated second-round C/P/B successor study; no DEV test-file access."""
from __future__ import annotations
import argparse
from dataclasses import replace
import gc
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import pickle
import random
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from benchmark_capsule_paths import (DATA, BUILD, COSTS, sha, object_sha, memory_bytes,
                                    load_plans, validate_rows)
from src.optimized_grag.retrieval.capsule_paths import build_metadata, audit_delivery
from src.optimized_grag.retrieval.capsule_paths_round2 import (
    build_boundary_extensions, diverse_postings, metadata_view, postings_hash, retrieve_round2)
from verify_capsule_paths_round2 import (verify_extensions, verify_matrix, summarize,
    inventory_history, identity_lines, normalize, select_cohort, bootstrap)

OLD = ROOT / 'artifacts/cache/capsule_paths/astra_paths_v2'
LAYA = Path('C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/t3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup')
RULE = dict(three_hop_gain=.01, overall_f1_em_at_least_B=True, short_f1_tolerance=.005,
            null_one_step_exact_parity=True, zero_violations=True, p50_ratio=1.20,
            p95_ratio=1.25, p95_ceiling_ms=50., H_gain_over_D=.01, tolerance=1e-12)
CONFIG = dict(modes=['B', 'D', 'H'], order=[['B','D','H'], ['D','H','B'], ['H','B','D']],
              budget=32000, rule=RULE, online='unchanged v2 mode B, base index, cap24 plans and lexbeam',
              construction_H='immutable added boundary memberships; base270->334, at most one additional radius edge',
              cohort='astra-round2-3hop-20261217-v1', cohort_n=500,
              bootstrap_confirmation_seed=6122618, bootstrap_regression_seed=6122617)


def dump(path, value, exclusive=False):
    with Path(path).open('x' if exclusive else 'w', encoding='utf8') as handle:
        json.dump(value, handle, indent=2)


def emit(event, **values):
    print(json.dumps(dict(event=event, **values)), flush=True)


def source_check():
    lock = json.loads((OLD / 'selection_lock.json').read_text())
    archive = json.loads((OLD / 'source_snapshot/manifest.json').read_text())
    assert archive['code'] == lock['fingerprints']['code']
    for relative, expected in archive['code'].items():
        assert sha(ROOT / relative) == sha(OLD / 'source_snapshot' / relative) == expected
    return lock


def pin_planner(output):
    import laya
    source = Path(laya.__file__).parent
    files = {str(p): sha(p) for p in sorted(source.rglob('*.py'))}
    files.update({str(p): sha(p) for p in sorted((LAYA / 'base').rglob('*')) if p.is_file()})
    checkpoint = LAYA / 'run/adapter_best.safetensors'
    files[str(checkpoint)] = sha(checkpoint)
    for name in ('laya_followup.py', 'laya_path_pilot.py'):
        files[str(ROOT / 'scripts' / name)] = sha(ROOT / 'scripts' / name)
    for relative in ('tokenizer/tokenizer.json','tokenizer/tokenizer_config.json','encoder/config.json'):
        assert (LAYA/'base'/relative).is_file(), 'Incomplete local planner assets'
    private = output/'private_base'
    shutil.copytree(LAYA/'base', private)
    from laya.agent import _fix_tokenizer_config
    _fix_tokenizer_config(str(private))
    private_files={str(p.relative_to(private)):sha(p) for p in sorted(private.rglob('*')) if p.is_file()}
    return dict(files=files, source=str(source), checkpoint=str(checkpoint),
                private_files=private_files, loader='local private_base/tokenizer and private_base/encoder only',
                cuda_bfloat16=True, cpu_threads=4, option_order='original', cap=24, schema_states=256)


def fingerprints(data, output):
    """Never inspect legacy samples, test plans, test predictions or test scores."""
    old = source_check()
    previous = old['fingerprints']['inputs']
    values = dict(build=sha(BUILD), costs=sha(COSTS), kb=sha(next(data.rglob('kb.txt'))),
                  dev_plans=sha(ROOT / 'artifacts/cache/capsule_pool_width/preds_dev_cap24.json'))
    assert all(values[k] == previous[k] for k in values)
    new_code = ['src/optimized_grag/retrieval/capsule_paths_round2.py',
                'scripts/benchmark_capsule_paths_round2.py', 'scripts/verify_capsule_paths_round2.py',
                'tests/test_capsule_paths_round2.py']
    return dict(inputs=values, legacy_expected=previous, old_lock_sha256=sha(OLD / 'selection_lock.json'),
                archived_sources=old['fingerprints']['code'], code={p: sha(ROOT / p) for p in new_code},
                dependencies={p: importlib.metadata.version(p) for p in ('numpy','torch','transformers','safetensors')},
                design_sha256=sha(ROOT/'docs/capsule_size_ablation/astra_3hop_round2_design.md'),
                planner_pin_sha256=sha(output / 'planner_pin.json'), config=CONFIG)


def context(data, output, modes):
    from capsule_3hop_campaign import load_common
    from capsule_generation_ablation import index_build
    started = time.perf_counter()
    graph, costs, header = load_common(data)
    with BUILD.open('rb') as handle:
        build = pickle.load(handle)
    index = index_build(build)
    before = memory_bytes()
    base = build_metadata(build.capsules, costs, graph_edges=graph.edges)
    assert base.build_audit['memberships'] == 2909763
    assert base.build_audit['max_seed_memberships'] == 3505
    assert max(map(len, build.supergraph.adjacency.values())) == 854
    metas = {'B': base}
    manifest, verification = None, None
    if 'D' in modes:
        metas['D'] = metadata_view(base, postings=diverse_postings(base))
    if 'H' in modes:
        views, manifest = build_boundary_extensions(build.capsules, graph.edges, costs)
        verification = verify_extensions(build.capsules, graph.edges, costs, manifest)
        hmeta = build_metadata(views, costs, graph_edges=graph.edges)
        hmeta = replace(hmeta, seed_memberships=base.seed_memberships)
        metas['H'] = metadata_view(hmeta, postings=diverse_postings(hmeta))
    derived = dict(edge_order_sha256=object_sha(list(graph.edges)),
                   postings={m: postings_hash(meta.postings) for m, meta in metas.items()},
                   manifest_version=manifest['manifest_version'] if manifest else None)
    after = memory_bytes()
    prep = dict(modes=modes, seconds=time.perf_counter() - started, before_aux=before,
                after_aux=after, incremental_rss_bytes=after['rss'] - before['rss'],
                base_build_audit=base.build_audit, derived=derived, H_verification=verification)
    emit('prepared', seconds=prep['seconds'], modes=modes, peak_mib=after['peak_rss']/2**20,
         derived=derived, H_verification=verification)
    return dict(graph=graph, costs=costs, header=header, index=index, base=base,
                metas=metas, manifest=manifest, build=build, preparation=prep)


def assert_derived(ctx, output):
    expected = json.loads((output / 'derived.json').read_text())
    actual = ctx['preparation']['derived']
    assert actual['edge_order_sha256'] == expected['edge_order_sha256']
    for m in actual['postings']:
        assert actual['postings'][m] == expected['postings'][m]
    if actual['manifest_version']:
        assert actual['manifest_version'] == expected['manifest_version']


def planner_infer(identities, output, filename):
    """Question-only exact cap24 inference; no answers/annotations accepted."""
    pin = json.loads((output / 'planner_pin.json').read_text())
    for path, expected in pin.get('files', {}).items():
        if sha(Path(path)) != expected:
            raise ValueError('Changed pinned planner input')
    import torch
    import laya_followup as followup
    from laya_followup import NativeKB, make_request, masked, packed, seed_of, KEYS
    torch.set_num_threads(4)
    if not torch.cuda.is_available():
        raise RuntimeError('Pinned planner CUDA unavailable')
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    private = output / 'private_base'
    assert {str(p.relative_to(private)):sha(p) for p in sorted(private.rglob('*')) if p.is_file()}==pin['private_files']
    model, tokenizer, _ = followup.load(private, training=False)
    assert {str(p.relative_to(private)):sha(p) for p in sorted(private.rglob('*')) if p.is_file()}==pin['private_files']
    followup.restore(model, Path(pin['checkpoint']))
    followup.merge_adapters(model)
    model.to(dtype=torch.bfloat16).eval()
    kb = NativeKB(next(DATA.rglob('kb.txt')), allow_repeated_relations=True)
    predictions, started = {}, time.perf_counter()
    for i, row in enumerate(identities):
        assert set(row) <= {'id', 'question', 'physical_line', 'hop'}
        question = row['question']
        t = time.perf_counter()
        options, counts = kb.candidates(question, seed_of(question), limit=24)
        assert counts['schema_states'] <= 256
        request, mapping = make_request(masked(question), options,
            random.Random(281126 + int(hashlib.sha256(question.encode()).hexdigest()[:8], 16)))
        batch = packed(tokenizer, [request])
        args = [batch[k].to('cuda') for k in KEYS]
        with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
            logits, _ = model(*args)
        probs = logits[0].float().softmax(-1)
        choice = mapping[list(mapping)[int(probs.argmax())]]
        predictions[row['id']] = dict(plan=[[r.upper(), d] for r,d in choice] if choice else None,
            confidence=float(probs.max()), elapsed_ms=(time.perf_counter()-t)*1000,
            n_options=len(options)+1, **counts)
        if (i+1) % 50 == 0:
            emit('planner_progress', done=i+1, total=len(identities))
    record = dict(rows=predictions, total_seconds=time.perf_counter()-started,
                  planner_pin_sha256=sha(output/'planner_pin.json'), identities_sha256=object_sha(identities),
                  timing='Real wall elapsed, candidate generation + packing + one CUDA inference; loading excluded')
    dump(output / filename, record, exclusive=True)
    del model, kb
    gc.collect()
    torch.cuda.empty_cache()
    return predictions


def stage_prepare(args):
    source_check()
    if args.output.exists():
        raise ValueError('Require a fresh round-two run directory')
    args.output.mkdir(parents=True)
    try:
        pin = pin_planner(args.output)
    except Exception as error:
        pin = dict(blocked=f'{type(error).__name__}: {error}', files={})
    dump(args.output/'planner_pin.json', pin)
    dump(args.output/'fingerprints.json', fingerprints(args.data,args.output))
    dump(args.output/'protocol.json', dict(config=CONFIG, test_access_before_lock=False,
        original_B_TEST3hop_F1=.7993379652208645, old_sources_verified=True))
    # Each mode's preparation is measured in its own fresh, deployable process.
    for mode in CONFIG['modes']:
        command=[sys.executable,'-B',__file__,'--stage','deploy','--mode',mode,
                 '--output',str(args.output),'--data',str(args.data)]
        with (args.output/f'deploy_{mode}.log').open('w',encoding='utf8') as handle:
            subprocess.run(command,check=True,stdout=handle,stderr=subprocess.STDOUT)
    ctx = context(args.data,args.output,CONFIG['modes'])
    for mode in CONFIG['modes']:
        deployed=json.loads((args.output/f'deploy_{mode}.json').read_text())['derived']
        assert deployed['postings'][mode]==ctx['preparation']['derived']['postings'][mode]
        if mode=='H': assert deployed['manifest_version']==ctx['manifest']['manifest_version']
    dump(args.output/'combined_preparation.json',ctx['preparation'])
    dump(args.output/'derived.json',ctx['preparation']['derived'])
    dump(args.output/'extension_manifest.json',ctx['manifest'])
    dump(args.output/'extension_verification.json',verify_extensions(
        ctx['build'].capsules,ctx['graph'].edges,ctx['costs'],ctx['manifest']))
    from capsule_pool_width_experiment import split_rows
    rows = split_rows(args.data,'dev')
    plans = load_plans('dev')
    ids = validate_rows(rows,plans)
    dump(args.output/'dev_samples.json',rows)
    dump(args.output/'dev_identity.json',dict(ids=ids,ids_sha256=object_sha(ids),samples_sha256=object_sha(rows)))
    assert fingerprints(args.data,args.output)==json.loads((args.output/'fingerprints.json').read_text())
    emit('prepare_complete')


def stage_deploy(args):
    ctx=context(args.data,args.output,[args.mode])
    dump(args.output/f'deploy_{args.mode}.json',ctx['preparation'])


def stage_inference_dev(args):
    from capsule_pool_width_experiment import split_rows
    cached=load_plans('dev')
    identities=[dict(id=r['id'],question=r['question']) for r in split_rows(args.data,'dev')]
    try:
        pin=json.loads((args.output/'planner_pin.json').read_text())
        if pin.get('blocked'):
            raise RuntimeError(pin['blocked'])
        plans=planner_infer(identities,args.output,'dev_inference_predictions.json')
        differences=[qid for qid in cached if qid in plans and plans[qid]['plan']!=cached[qid]['plan']]
        passed=len(plans)==len(cached)==300 and not differences
        parity=dict(passed=passed,n=300,mismatches=differences,
                    nulls=sum(r['plan'] is None for r in plans.values()))
    except Exception as error:
        parity=dict(passed=False,blocked=f'{type(error).__name__}: {error}')
    dump(args.output/'inference_dev_parity.json',parity,exclusive=True)
    emit('inference_dev_parity',**parity)


def measure(row, plan, mode, ctx, maps):
    from capsule_3hop_campaign import run_reader
    from score_microsoft_comparison import pack_capsules
    from src.adapters.datasets.metaqa import _entity_id
    seed=_entity_id(re.search(r'\[([^]]+)\]',row['question']).group(1))
    t=time.perf_counter()
    delivery,meta=retrieve_round2(ctx['index'],seed,plan,ctx['base'],ctx['metas'][mode],
        ctx['costs'],ctx['header'],32000,mode,pack_capsules)
    retrieval=(time.perf_counter()-t)*1000
    t=time.perf_counter()
    prediction=run_reader('lexbeam',ctx['graph'],seed,plan,delivery.allowed,row['question'],None)
    reader=(time.perf_counter()-t)*1000
    audit=audit_delivery(delivery,meta,ctx['costs'],ctx['header'],32000)
    ep,cp=maps
    facts=sorted([ep[e],cp[delivery.sources[e]]] for e in delivery.allowed)
    proof=sorted([ep[e],cp[delivery.sources[e]],int(e not in ctx['base'].capsules[delivery.sources[e]].edge_ids)]
                 for e in delivery.allowed)
    active_H=mode=='H' and plan is not None and len(plan)>1
    version=ctx['manifest']['manifest_version'] if active_H else 'base-v2'
    if delivery.counters['fallback']:
        assert not any(item[2] for item in proof),'Fallback leaked augmented evidence'
    rec=dict(id=row['id'],hop=row['hop'],approach=mode,pass_index=0,
        retrieval_ms=retrieval,reader_ms=reader,total_ms=retrieval+reader,
        selected_facts=len(delivery.allowed),context_tokens=delivery.tokens,
        evidence_sha256=object_sha(facts),proof_sha256=object_sha([version,proof]),
        prediction_sha256=object_sha(sorted(prediction[0])),prediction=sorted(prediction[0]),
        base_seed_memberships=ctx['base'].seed_memberships.get(seed,0),
        admitted_payload_memberships=sum(len(meta.capsules[c].edge_ids) for c in delivery.admitted),
        overflow=bool(prediction[1]),manifest_version=version,**audit,**delivery.counters)
    return rec,dict(id=row['id'],approach=mode,facts=proof,manifest_version=version,
                    admitted=delivery.admitted,fallback=delivery.counters['fallback']),delivery.allowed


def score_record(rec,allowed,row,plan,ctx):
    from capsule_generation_ablation import execute,score
    from src.adapters.datasets.metaqa import _entity_id
    gold={_entity_id(a) for a in row['answers']}
    rec.update({k:score(set(rec['prediction']),gold)[k] for k in ('f1','em','recall')})
    seed=_entity_id(re.search(r'\[([^]]+)\]',row['question']).group(1))
    strict=execute(ctx['graph'],seed,plan,allowed)[0] if plan else set()
    rec['strict_f1']=score(strict,gold)['f1']


def maps_for(ctx):
    return ({e:i for i,e in enumerate(ctx['graph'].edges)},
            {c:i for i,c in enumerate(sorted(ctx['base'].capsules))})


def warm(ctx,plans,rows,modes,maps):
    for mode in modes:
        for row in (rows[0],rows[100],rows[200]):
            measure(row,plans[row['id']]['plan'],mode,ctx,maps)


def stage_dev(args):
    before=fingerprints(args.data,args.output)
    assert before==json.loads((args.output/'fingerprints.json').read_text())
    rows=json.loads((args.output/'dev_samples.json').read_text())
    plans=load_plans('dev')
    validate_rows(rows,plans)
    ctx=context(args.data,args.output,CONFIG['modes'])
    assert_derived(ctx,args.output)
    dump(args.output/'dev_harness_preparation.json',ctx['preparation'])
    maps=maps_for(ctx)
    warm(ctx,plans,rows,CONFIG['modes'],maps)
    old={r['id']:r for r in json.loads((OLD/'dev_pass0.json').read_text()) if r['approach']=='B'}
    all_rows=[]
    with (args.output/'dev_proofs.jsonl').open('x',encoding='utf8') as proof_file:
        for repeat,order in enumerate(CONFIG['order']):
            records=[]
            for mode in order:
                for i,row in enumerate(rows):
                    rec,proof,allowed=measure(row,plans[row['id']]['plan'],mode,ctx,maps)
                    rec['pass_index']=repeat
                    score_record(rec,allowed,row,plans[row['id']]['plan'],ctx)
                    if mode=='B':
                        assert all(rec[k]==old[row['id']][k] for k in ('evidence_sha256','prediction_sha256','f1','em'))
                    records.append(rec)
                    if repeat==0:
                        proof_file.write(json.dumps(proof,separators=(',',':'))+'\n')
                    if (i+1)%100==0: emit('dev_progress',repeat=repeat,mode=mode,n=i+1)
                emit('dev_cell',repeat=repeat,**next(r for r in summarize(records) if r['approach']==mode and r['hop']==0))
            dump(args.output/f'dev_pass{repeat}.json',records,exclusive=True)
            all_rows.extend(records)
    verification=verify_matrix(all_rows,[r['id'] for r in rows],plans)
    assert fingerprints(args.data,args.output)==before
    dump(args.output/'dev_results.json',dict(protocol=CONFIG,rows=all_rows,summary=verification['summary']))
    dump(args.output/'independent_dev_audit.json',verification)
    emit('dev_complete',selection=verification['selection'])


def valid_lock(args):
    if args.lock is None:
        raise ValueError('Post-freeze stage requires --lock')
    lock=json.loads(args.lock.read_text())
    payload=dict(lock);claimed=payload.pop('lock_sha256')
    assert object_sha(payload)==claimed and lock['fingerprints']==fingerprints(args.data,args.output)
    assert lock['dev_results_sha256']==sha(args.output/'dev_results.json')
    assert lock['dev_audit_sha256']==sha(args.output/'independent_dev_audit.json')
    assert lock['extension_manifest_sha256']==sha(args.output/'extension_manifest.json')
    assert lock['inference_parity_sha256']==sha(args.output/'inference_dev_parity.json')
    for name, expected in lock['stage_hashes'].items():
        assert sha(args.output/name)==expected, 'Changed frozen stage artifact'
    return lock


def stage_freeze(args):
    assert json.loads((args.output/'fingerprints.json').read_text())==fingerprints(args.data,args.output)
    results=json.loads((args.output/'dev_results.json').read_text())
    ids=json.loads((args.output/'dev_identity.json').read_text())['ids']
    audit=verify_matrix(results['rows'],ids,load_plans('dev'))
    assert audit==json.loads((args.output/'independent_dev_audit.json').read_text())
    assert audit['summary']==results['summary']
    parity=json.loads((args.output/'inference_dev_parity.json').read_text())
    from verify_capsule_paths_round2 import verify_run
    dump(args.output/'pre_freeze_proof_audit.json',verify_run(args.output,args.data),exclusive=True)
    stage_files=['protocol.json','derived.json','extension_manifest.json','extension_verification.json',
        'dev_samples.json','dev_identity.json','dev_proofs.jsonl','pre_freeze_proof_audit.json',
        'combined_preparation.json',*[f'deploy_{m}.json' for m in CONFIG['modes']]]
    lock=dict(fingerprints=fingerprints(args.data,args.output),selection=audit['selection'],
        dev_results_sha256=sha(args.output/'dev_results.json'),dev_audit_sha256=sha(args.output/'independent_dev_audit.json'),
        extension_manifest_sha256=sha(args.output/'extension_manifest.json'),
        inference_parity_sha256=sha(args.output/'inference_dev_parity.json'),fresh_inference_eligible=parity['passed'],
        dev_ids_sha256=object_sha(ids),derived=json.loads((args.output/'derived.json').read_text()),
        frozen_before_test=True,regression_eligible=audit['selection']['challenger_qualified'],
        confirmation_independent_of_regression=True)
    lock['stage_hashes']={p:sha(args.output/p) for p in stage_files}
    lock['lock_sha256']=object_sha(lock)
    dump(args.output/'selection_lock.json',lock,exclusive=True)
    emit('frozen',selection=lock['selection'],fresh_inference_eligible=parity['passed'])


def historical_roots():
    parent=Path('D:/Coding/S7/Final - yr - multi sub')
    t3=Path('C:/Users/tharu/.t3/worktrees/Final - yr - multi sub')
    return [parent,*sorted(t3.iterdir())] if t3.exists() else [parent,t3]


def stage_cohort(args):
    lock=valid_lock(args)
    dump(args.output/'cohort_started.json',dict(lock=lock['lock_sha256']),exclusive=True)
    from src.adapters.datasets.metaqa import _find_metaqa_file
    official=[]
    for hop in (1,2,3):
        for split in ('train','dev','test'):
            official.extend(identity_lines(_find_metaqa_file(args.data,f'{hop}-hop','vanilla',f'qa_{split}.txt'),hop,split))
    history=inventory_history(historical_roots(),args.output,official)
    exclusions=set(history['normalized_questions'])
    prior=set(history['ids'])
    train_dev_sources={}
    for hop in (1,2,3):
        for split in ('train','dev'):
            path=_find_metaqa_file(args.data,f'{hop}-hop','vanilla',f'qa_{split}.txt')
            exclusions.update(normalize(r['question']) for r in identity_lines(path,hop,split))
            train_dev_sources[str(path)]=sha(path)
    # Explicitly include the legacy panel and all mapped historical physical IDs.
    legacy=json.loads((ROOT/'artifacts/cache/hop_depth_indexed/protocol.json').read_text())
    prior.update(legacy['ids'])
    test_identities={}
    for hop in (1,2,3):
        path=_find_metaqa_file(args.data,f'{hop}-hop','vanilla','qa_test.txt')
        for row in identity_lines(path,hop,'test'):
            if row['id'] in prior:
                exclusions.add(normalize(row['question']))
            if hop==3: test_identities[row['id']]=row
    path=_find_metaqa_file(args.data,'3-hop','vanilla','qa_test.txt')
    rows,eligible=select_cohort(test_identities.values(),prior,exclusions)
    history.update(train_dev_sources=train_dev_sources,excluded_ids_count=len(prior),
                   excluded_normalized_questions=len(exclusions),eligible_count=eligible,
                   identity_only=True,legacy_panel_explicitly_excluded=True)
    dump(args.output/'history_manifest.json',history,exclusive=True)
    cohort=dict(rows=rows,eligible_count=eligible,n=len(rows),ids_sha256=object_sha([r['id'] for r in rows]),
        identities_sha256=object_sha(rows),source_sha256=sha(path),history_manifest_sha256=sha(args.output/'history_manifest.json'),
        normalization='NFKC/casefold/whitespace; brackets preserved',selection=CONFIG['cohort'],
        exclusions_sha256=object_sha([sorted(prior),sorted(exclusions)]),label=history['label'])
    dump(args.output/'cohort_manifest.json',cohort,exclusive=True)
    dump(args.output/'cohort_exclusions.json',dict(ids=sorted(prior),questions=sorted(exclusions)),exclusive=True)
    if len(rows)!=500:
        dump(args.output/'confirmation_blocked.json',dict(reason='Fewer than 500 eligible identities',eligible=eligible))
    elif not lock['fresh_inference_eligible']:
        dump(args.output/'confirmation_blocked.json',dict(reason='DEV pinned-planner parity unavailable or failed'))
    else:
        try:
            planner_infer(rows,args.output,'cohort_predictions.json')
        except Exception as error:
            dump(args.output/'confirmation_blocked.json',dict(reason=f'{type(error).__name__}: {error}'))
    dump(args.output/'cohort_ready.json',dict(cohort_sha256=sha(args.output/'cohort_manifest.json'),
        predictions_sha256=sha(args.output/'cohort_predictions.json') if (args.output/'cohort_predictions.json').exists() else None),exclusive=True)
    emit('cohort_ready',n=len(rows),eligible=eligible,label=history['label'])


def post_context(args,modes):
    ctx=context(args.data,args.output,modes)
    assert_derived(ctx,args.output)
    rows=json.loads((args.output/'dev_samples.json').read_text())
    warm(ctx,load_plans('dev'),rows,modes,maps_for(ctx))
    return ctx,maps_for(ctx)


def stage_regression(args):
    lock=valid_lock(args)
    assert (args.output/'cohort_ready.json').exists(),'Prepare identities/predictions first'
    if not lock['regression_eligible']:
        dump(args.output/'regression_skipped.json',dict(reason='No challenger passed frozen DEV gates'),exclusive=True)
        return
    dump(args.output/'regression_started.json',dict(lock=lock['lock_sha256']),exclusive=True)
    matched=ROOT/'artifacts/cache/hop_depth_indexed'
    assert sha(matched/'protocol.json')==lock['fingerprints']['legacy_expected']['matched_protocol']
    protocol=json.loads((matched/'protocol.json').read_text())
    rows=json.loads((matched/'samples.json').read_text())
    assert hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()==protocol['sample_sha256']
    plan_path=ROOT/'artifacts/cache/capsule_pool_width/preds_test_cap24.json'
    assert sha(plan_path)==lock['fingerprints']['legacy_expected']['test_plans']
    plans=load_plans('test');validate_rows(rows,plans,expected_ids=protocol['ids'])
    winner=lock['selection']['winner'];modes=['B',winner]
    ctx,maps=post_context(args,modes)
    import pandas as pd
    assert pd.read_parquet(ROOT/'artifacts/cache/microsoft_graphrag/relationships.parquet')['id'].tolist()==list(ctx['graph'].edges)
    old={r['id']:r for r in json.loads((OLD/'results.json').read_text())['rows']}
    records=[]
    with (args.output/'regression_proofs.jsonl').open('x',encoding='utf8') as proofs:
        for i,row in enumerate(rows):
            for mode in modes[::1 if i%2==0 else -1]:
                rec,proof,allowed=measure(row,plans[row['id']]['plan'],mode,ctx,maps)
                score_record(rec,allowed,row,plans[row['id']]['plan'],ctx)
                if mode=='B':
                    assert all(rec[k]==old[row['id']][k] for k in ('f1','em','evidence_sha256','prediction_sha256'))
                records.append(rec);proofs.write(json.dumps(proof,separators=(',',':'))+'\n')
            if (i+1)%100==0: emit('regression_progress',n=i+1)
    summary=summarize(records)
    dump(args.output/'regression_all.json',dict(protocol=protocol,rows=records,summary=summary),exclusive=True)
    for mode,filename,label in ((winner,'results.json','capsule_improved'),('B','paired_incumbent.json','capsule_incumbent')):
        own_protocol=dict(protocol,round2_variant=winner,construction=CONFIG['construction_H'] if winner=='H' else 'Base frozen capsules; diversified postings',
            lock_sha256=lock['lock_sha256'],paired_incumbent=str(args.output/'paired_incumbent.json'),
            timing='Same-run paired B vs frozen winner; planner inference/answer LLM excluded',
            method='Plan-aware partial-capsule evidence; Microsoft fixed-depth indexed BFS is plan-blind')
        dump(args.output/filename,dict(protocol=own_protocol,
            rows=[dict(r,approach=label) for r in records if r['approach']==mode],
            summary=[dict(r,approach=label) for r in summary if r['approach']==mode]),exclusive=True)
    deltas=[]
    for hop in (0,1,2,3):
        group=records if hop==0 else [r for r in records if r['hop']==hop]
        # Overall draws are stratified within hops; per-hop pairs share indices.
        if hop:
            deltas.append(dict(hop=hop,**bootstrap(group,winner,seed=6122617)))
        else:
            deltas.append(dict(hop=0,**bootstrap(group,winner,seed=6122617,stratified=True)))
    dump(args.output/'regression_deltas.json',deltas,exclusive=True)
    emit('regression_complete',summary=summary)


def stage_confirmation(args):
    lock=valid_lock(args)
    if (args.output/'confirmation_blocked.json').exists():
        emit('confirmation_blocked',**json.loads((args.output/'confirmation_blocked.json').read_text()));return
    ready=json.loads((args.output/'cohort_ready.json').read_text())
    assert ready['cohort_sha256']==sha(args.output/'cohort_manifest.json')
    assert ready['predictions_sha256']==sha(args.output/'cohort_predictions.json')
    dump(args.output/'confirmation_started.json',dict(lock=lock['lock_sha256'],**ready),exclusive=True)
    manifest=json.loads((args.output/'cohort_manifest.json').read_text());rows=manifest['rows']
    plans=json.loads((args.output/'cohort_predictions.json').read_text())['rows']
    assert len(rows)==len(plans)==500 and len({r['id'] for r in rows})==500
    assert set(plans)=={r['id'] for r in rows}
    winner=lock['selection']['winner'];modes=['B'] if winner=='B' else ['B',winner]
    ctx,maps=post_context(args,modes)
    records=[];allowed_sets=[]
    with (args.output/'confirmation_proofs.jsonl').open('x',encoding='utf8') as proofs:
        for i,row in enumerate(rows):
            for mode in modes[::1 if i%2==0 else -1]:
                rec,proof,allowed=measure(row,plans[row['id']]['plan'],mode,ctx,maps)
                records.append(rec);allowed_sets.append(allowed)
                proofs.write(json.dumps(proof,separators=(',',':'))+'\n')
            if (i+1)%100==0: emit('confirmation_progress',n=i+1)
    # All predictions/proofs are committed and hashed before the first answer join.
    dump(args.output/'confirmation_unscored.json',dict(rows=records),exclusive=True)
    dump(args.output/'confirmation_evidence_lock.json',dict(
        outputs_sha256=sha(args.output/'confirmation_unscored.json'),
        proofs_sha256=sha(args.output/'confirmation_proofs.jsonl'),cohort=ready),exclusive=True)
    from src.adapters.datasets.metaqa import _find_metaqa_file
    path=_find_metaqa_file(args.data,'3-hop','vanilla','qa_test.txt')
    assert sha(path)==manifest['source_sha256']
    wanted={r['physical_line']:r for r in rows}
    gold={}
    with path.open(encoding='utf8') as handle:
        for line,raw in enumerate(handle):
            if line in wanted:
                q,sep,answers=raw.rstrip('\r\n').partition('\t')
                assert sep and q==wanted[line]['question']
                gold[wanted[line]['id']]=answers.split('|')
    assert len(gold)==500
    by_id={r['id']:r for r in rows}
    for rec,allowed in zip(records,allowed_sets):
        row=dict(by_id[rec['id']],answers=gold[rec['id']])
        score_record(rec,allowed,row,plans[rec['id']]['plan'],ctx)
    result=dict(protocol=dict(label=manifest['label'],cohort_sha256=ready['cohort_sha256'],primary=winner,
        no_reselection=True,not_pooled_with_TEST300=True),rows=records,summary=summarize(records),
        confirmation=bootstrap(records,winner))
    dump(args.output/'confirmation_results.json',result,exclusive=True)
    emit('confirmation_complete',confirmation=result['confirmation'])


def stage_verify(args):
    lock=valid_lock(args)
    from verify_capsule_paths_round2 import verify_run
    report=verify_run(args.output,args.data)
    dump(args.output/'final_verification.json',report)
    write_report(args.output,lock,report)
    emit('verified',**report)


def write_report(output,lock,verification):
    audit=json.loads((output/'independent_dev_audit.json').read_text())
    by={(r['approach'],r['hop']):r for r in audit['summary']}
    lines=['# Capsule coverage round two','',
        'B is the frozen incumbent. D greedily diversifies four offline capsule-ID postings. '
        'H also adds bounded missing KB facts to immutable host views: boundary allowance 270→334 and '
        'at most one extra radius edge. H changes construction; all methods preserve the base ordered seed pool, '
        'cap-24 predicted plans, lexbeam reader, 32k ceiling and online limits. No gold labels enter routing.','',
        '| DEV | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | Total p50/p95 ms |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for mode in CONFIG['modes']:
        r=by[mode,0]
        lines.append(f"| {mode} | {by[mode,1]['f1']:.5f} | {by[mode,2]['f1']:.5f} | {by[mode,3]['f1']:.5f} | {r['f1']:.5f} | {r['em']:.5f} | {r['total_ms_p50']:.2f}/{r['total_ms_p95']:.2f} |")
    lines+=['',f"Frozen selection: **{lock['selection']['winner']}**. Three rotating measured passes, 2,700 complete rows, "
        '900 deterministic method/question pairs. B reproduces archived DEV evidence, predictions and scores exactly. '
        'Acceptance requires +.0100 three-hop F1, preserved overall F1/EM and short hops, exact null/one-step parity, '
        'zero violations, p50≤1.20B and p95≤min(1.25B,50 ms).','']
    for mode,result in lock['selection']['acceptance'].items():
        lines.append(f"{mode}: {'PASS' if result['passed'] else 'FAIL'}; failed checks: " + ', '.join(k for k,v in result['checks'].items() if not v) + '.')
    lines+=['',f"Lock SHA-256 `{lock['lock_sha256']}`. Incumbent B's historical TEST3-hop F1 .799338 remains the prior reference.",
        'Inference parity: '+json.dumps(json.loads((output/'inference_dev_parity.json').read_text())), '']
    for mode in CONFIG['modes']:
        prep=json.loads((output/f'deploy_{mode}.json').read_text())
        lines.append(f"Fresh-process {mode} preparation: {prep['seconds']:.2f} s; peak working set {prep['after_aux']['peak_rss']/2**20:.1f} MiB; auxiliary working-set delta {prep['incremental_rss_bytes']/2**20:.1f} MiB.")
    ext=json.loads((output/'extension_verification.json').read_text())
    lines+=['','Independent H build audit: '+json.dumps(ext), '']
    if (output/'regression_all.json').exists():
        regression=json.loads((output/'regression_all.json').read_text())
        lines+=['| Historical TEST regression | Hop | F1 | EM | Total p50/p95 ms |','|---|---:|---:|---:|---:|']
        for r in regression['summary']:
            lines.append(f"| {r['approach']} | {r['hop']} | {r['f1']:.5f} | {r['em']:.5f} | {r['total_ms_p50']:.2f}/{r['total_ms_p95']:.2f} |")
        lines+=['','Legacy B predictions/proofs/scores match v2. No selection follows regression; intervals are saved separately.','']
    else: lines+=['No challenger qualified for legacy regression; retain B.','']
    if (output/'confirmation_results.json').exists():
        confirmation=json.loads((output/'confirmation_results.json').read_text())
        lines+=['Fresh three-hop TEST500 confirmation: **disjoint from documented history only**. '
            'Identities exclude documented histories and all vanilla train/dev question texts. '
            'All evidence/reader outputs were hashed before official answer joins. No cases were replaced. '
            'The cohort is independent of regression outcome and is never pooled with TEST300.','',
            'Primary confirmation: '+json.dumps(confirmation['confirmation']), '']
    elif (output/'confirmation_blocked.json').exists():
        lines+=['Fresh confirmation blocked: '+json.dumps(json.loads((output/'confirmation_blocked.json').read_text())),'']
    lines+=['Final independent verification: '+json.dumps(verification),'',
        'All online lookup, expansion, packing, attempted routes and fallback are timed. Preparation, scoring and proof unions '
        'are outside timing; planner inference and final answer generation are excluded. Microsoft rows in the parent report '
        'remain the three fixed indexed BFS extensions of GraphRAG 3.3.0 LocalSearchMixedContext; no native hop switch exists. '
        'Papers, ZIPs and first-cycle reports are preserved.','']
    (ROOT/'docs/capsule_size_ablation/capsule_paths_round2_results.md').write_text('\n'.join(lines),encoding='utf8')


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--stage',required=True,choices=['prepare','deploy','inference-dev','dev','freeze','cohort','regression','confirmation','verify'])
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--data',type=Path,default=DATA)
    parser.add_argument('--mode',choices=CONFIG['modes'])
    parser.add_argument('--lock',type=Path)
    args=parser.parse_args();args.output=args.output.resolve()
    allowed=(ROOT/'artifacts/cache/capsule_paths').resolve()
    if not args.output.is_relative_to(allowed) or args.output==allowed or args.output==OLD:
        raise ValueError('Require isolated round-two output directory')
    if os.environ.get('PYTHONHASHSEED')!='0': raise ValueError('Require PYTHONHASHSEED=0')
    globals()['stage_'+args.stage.replace('-','_')](args)


if __name__=='__main__': main()
