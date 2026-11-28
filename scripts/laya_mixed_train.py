"""Opt-in sealed V1 bundle training. No production writes, downloads or quantization."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import random
import platform
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', USE_TF='0', TOKENIZERS_PARALLELISM='false')
from laya_followup import load, attach_adapters, save_delta, KEYS, write_json
from build_combined_planner_dataset import digest

DATA = Path('C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/t3-f6701af0-9c58bf0152eb5c6f/artifacts/cache/combined_graph_planner_v1')
OUT = ROOT/'artifacts/cache/laya_mixed'
SEED = 281129


def restore(model,path):
    """Restore only this experiment's head/adapter delta, preserving base dtype."""
    from safetensors.torch import load_file
    weights=load_file(str(path))
    assert all(not k.startswith('encoder.') or 'lora_' in k for k in weights)
    if any('lora_' in k for k in weights):attach_adapters(model)
    missing,unexpected=model.load_state_dict(weights,strict=False)
    assert not unexpected and all(k.startswith('encoder.') for k in missing)


def read_data(data, tok):
    from laya.train import items_from_rows, encode_item
    manifest = json.loads((data/'v1_manifest.json').read_text())
    index = {}
    with (data/'v1_provenance.jsonl').open(encoding='utf8') as f:
        for line in f:
            p = json.loads(line)
            index[p['input_sha256']] = {k:p[k] for k in ('record_id','source','category','packing','id','question')}
    result = {}
    for split in ('train','validation'):
        path = data/f'v1_{split}.jsonl'
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest['files'][path.name]['sha256']
        rows = []
        with path.open(encoding='utf8') as f:
            for line in f:
                r = json.loads(line)
                p = index[digest(dict(state=r['state'],questions=r['questions']))]
                budget = p['packing']['max_len']
                items, skipped = items_from_rows(tok,[r],budget,256)
                assert len(items)==1 and not skipped, skipped
                encoded = encode_item(tok,items[0],budget,256)
                assert len(encoded['ids']) == p['packing']['tokens'], (p,len(encoded['ids']))
                none = next(j for j,(k,v) in enumerate(r['questions']['evidence']['criteria'].items()) if v.startswith('none:'))
                rows.append(dict(item=items[0],meta=p,budget=budget,none=none,encoded=encoded))
        result[split]=rows
    return result,manifest


def subset(rows, per_source=120):
    groups=defaultdict(list)
    for r in rows: groups[r['meta']['source'],r['meta']['category']].append(r)
    rng=random.Random(SEED)
    for g in groups.values():rng.shuffle(g)
    selected=[]
    for source in sorted({s for s,c in groups}):
        buckets=[v[:] for (s,c),v in sorted(groups.items()) if s==source]
        chosen=[]
        while len(chosen)<per_source and any(buckets):
            for b in buckets:
                if b and len(chosen)<per_source:chosen.append(b.pop())
        selected+=chosen
    return selected


def batch(tok, rows, rng=None):
    from laya.common import collate_items
    from laya.train import encode_item, draw_option_order
    encoded=[encode_item(tok,r['item'],r['budget'],256,draw_option_order(r['item'],rng,('choice',))) if rng else r['encoded'] for r in rows]
    return collate_items([encoded],tok.pad_token_id)


def micro_size(rows):
    longest=max(r['budget'] for r in rows)
    return 4 if longest<=512 else 2 if longest<=1024 else 1


def logits_for(model,b):
    import torch
    with torch.autocast('cuda',dtype=torch.bfloat16):
        z,_=model(*(b[k].to('cuda') for k in KEYS))
    return z.float().masked_fill(~b['marker_mask'].to('cuda'),-1e9)


def evaluate(model,tok,rows):
    import torch
    model.eval();results=defaultdict(list)
    order=sorted(rows,key=lambda r:len(r['encoded']['ids']))
    with torch.inference_mode():
        start=0
        while start<len(order):
            chunk=order[start:start+micro_size(order[start:start+4])];start+=len(chunk)
            b=batch(tok,chunk);z=logits_for(model,b);logp=z.log_softmax(-1).cpu();target=b['target']
            for j,r in enumerate(chunk):
                pred=int(z[j].argmax());t=target[j]
                entropy=float(-(t*t.clamp_min(1e-9).log()).sum())
                results[r['meta']['source']].append(dict(loss=float(-(t*logp[j]).sum()),entropy=entropy,
                    correct=bool(t[pred]>0),none=pred==r['none'],none_target=bool(t[r['none']]>0)))
    by_source={s:dict(n=len(rr),loss=sum(r['loss'] for r in rr)/len(rr),
        excess_loss=sum(r['loss']-r['entropy'] for r in rr)/len(rr),
        accuracy=sum(r['correct'] for r in rr)/len(rr),none_rate=sum(r['none'] for r in rr)/len(rr),
        none_targets=sum(r['none_target'] for r in rr)) for s,rr in results.items()}
    return dict(sources=by_source,macro_loss=sum(r['loss'] for r in by_source.values())/len(by_source),
        macro_accuracy=sum(r['accuracy'] for r in by_source.values())/len(by_source))


def train(args):
    import torch
    import psutil
    torch.set_num_threads(4);torch.manual_seed(SEED);random.seed(SEED)
    out=args.out;out.mkdir(parents=True,exist_ok=True)
    model,tok,cfg=load(args.base,training=True)
    rows,manifest=read_data(args.data,tok)
    val=subset(rows['validation']);train_rows=rows['train']
    config=dict(seed=SEED,base=str(args.base),base_revision=manifest['base_revision'],sdk_revision=manifest['sdk_revision'],
        base_sha256=hashlib.sha256((args.base/'model.safetensors').read_bytes()).hexdigest(),
        python=platform.python_version(),torch=torch.__version__,gpu=torch.cuda.get_device_name(),host_ram_bytes=psutil.virtual_memory().total,
        sdk_version='0.5.6',precision='BF16 reader/autocast; FP32 head/adapters',integer_quantization=False,
        init='fresh pinned pretrained base, no old learned weights',head_max_len=256,all_train_records=len(train_rows),
        all_validation_records=len(rows['validation']),excluded_train_records=0,excluded_validation_records=0,
        train_counts=Counter(r['meta']['source'] for r in train_rows),source_weights=manifest['source_weights'],
        token_budgets=manifest['token_buckets'],data_files=manifest['files'],epochs_cap=args.epochs,patience=args.patience,
        effective_batch=16,micro_batches={'<=512':4,'<=1024':2,'<=2048':1},head_lr=3e-4,adapter_lr=1e-4,rank=8,
        validation_ids=[r['meta']['record_id'] for r in val],validation_selection='fixed round-robin categories, up to 120/source',
        max_updates=args.max_updates)
    if args.resume:
        config['previous_run_config']=json.loads((out/'config.json').read_text())
        config['resume_from_update']=torch.load(out/'optimizer_last.pt',map_location='cpu',weights_only=False)['updates']
    write_json(out/'config.json',config)
    initial=json.loads((out/'pretrained_validation.json').read_text()) if args.resume else evaluate(model,tok,val)
    write_json(out/'pretrained_validation.json',initial)
    print(json.dumps(dict(event='pretrained',**initial)),flush=True)
    attach_adapters(model)
    model.encoder.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    for n,p in model.named_parameters():
        p.requires_grad_(not n.startswith('encoder.') or 'lora_' in n)
        if p.requires_grad:p.data=p.data.float()
    params=[p for p in model.parameters() if p.requires_grad]
    opt=torch.optim.AdamW([dict(params=[p for n,p in model.named_parameters() if p.requires_grad and not n.startswith('encoder.')],lr=3e-4),
        dict(params=[p for n,p in model.named_parameters() if p.requires_grad and n.startswith('encoder.')],lr=1e-4)],weight_decay=.01)
    per_epoch=math.ceil(len(train_rows)/16)
    scheduler=torch.optim.lr_scheduler.LambdaLR(opt,lambda step:min(1.,(step+1)/100)*(.2+.8*.5*(1+math.cos(math.pi*min(step,args.epochs*per_epoch)/(args.epochs*per_epoch)))))
    best=math.inf;stale=0;updates=0;history=[];started=time.perf_counter();rng=random.Random(SEED)
    resume_state=None;start_epoch=0;elapsed_prior=0
    if args.resume:
        restore(model,out/'mixed_last.safetensors')
        resume_state=torch.load(out/'optimizer_last.pt',map_location='cpu',weights_only=False)
        opt.load_state_dict(resume_state['optimizer']);scheduler.load_state_dict(resume_state['scheduler'])
        updates=resume_state['updates'];start_epoch=resume_state['epoch']
        history=json.loads((out/'curve.json').read_text())['history'];elapsed_prior=history[-1]['seconds']
        best=next(h['validation']['macro_loss'] for h in reversed(history) if h['best'])
        for h in reversed(history):
            if h['best']:break
            stale+=1
    # A short integration check verifies the changed task's actual distribution and shuffle.
    checks=[]
    from laya.train import encode_item
    for r in subset(train_rows,2):
        enc=r['encoded'];perm=list(reversed(range(len(enc['target']))))
        shuffled=encode_item(tok,r['item'],r['budget'],256,perm)
        assert shuffled['target']==[enc['target'][i] for i in perm]
        assert abs(sum(enc['target'])-1)<1e-6
        checks.append(dict(id=r['meta']['record_id'],tokens=len(enc['ids']),target=enc['target'],reverse_target=shuffled['target']))
    write_json(out/'integration.json',dict(shuffle_checks=checks))
    for epoch in range(start_epoch,args.epochs):
        # Length-sorted shuffled windows retain every record once/epoch.
        shuffled=list(train_rows);rng.shuffle(shuffled)
        windows=[]
        for start in range(0,len(shuffled),256):
            bucket=sorted(shuffled[start:start+256],key=lambda r:len(r['encoded']['ids']))
            windows += [bucket[j:j+16] for j in range(0,len(bucket),16)]
        rng.shuffle(windows);loss_sum=0.;weight_sum=0.;skip_windows=0
        if resume_state is not None:
            if 'windows' in resume_state:
                lookup={r['meta']['record_id']:r for r in train_rows}
                windows=[[lookup[rid] for rid in w] for w in resume_state['windows']]
                skip_windows=resume_state['next_window']
            else:
                # Legacy first-epoch checkpoint: regenerate its identical
                # shuffled windows, then restore the saved option RNG.
                assert start_epoch==0
                skip_windows=updates
            rng.setstate(resume_state['rng']);torch.set_rng_state(resume_state['torch_rng'])
            torch.cuda.set_rng_state(resume_state['cuda_rng']);resume_state=None
        for window_idx,window in enumerate(windows):
            if window_idx<skip_windows:continue
            model.train();model.encoder.train();opt.zero_grad(set_to_none=True)
            # Dataset-level mean weight is one; fixed window-size denominator
            # gives each source equal total expected loss without oversampling.
            micro=micro_size(window)
            for start in range(0,len(window),micro):
                chunk=window[start:start+micro];b=batch(tok,chunk,rng);z=logits_for(model,b)
                t=b['target'].to('cuda');losses=-(t*z.log_softmax(-1)).sum(-1)
                weights=torch.tensor([manifest['source_weights'][r['meta']['source']] for r in chunk],device='cuda')
                loss=(losses*weights).sum()/len(window);loss.backward()
                loss_sum+=float((losses.detach()*weights).sum());weight_sum+=float(weights.sum())
            norm=float(torch.nn.utils.clip_grad_norm_(params,1.))
            assert math.isfinite(norm),norm
            if updates==0:
                gradients={n:float(p.grad.norm()) for n,p in model.named_parameters() if p.grad is not None and (n.startswith('scorer.') or n.endswith('lora_B'))}
                assert any(v>0 for k,v in gradients.items() if 'lora_B' in k)
                write_json(out/'gradient_check.json',dict(norm=norm,gradients=gradients,trainable=sum(p.numel() for p in params)))
            opt.step();scheduler.step();updates+=1
            if updates%200==0:
                print(json.dumps(dict(event='progress',epoch=epoch+1,updates=updates,weighted_loss=loss_sum/weight_sum,
                    seconds=elapsed_prior+time.perf_counter()-started,free_host_mib=psutil.virtual_memory().available/2**20)),flush=True)
            due=(updates%600==0 or window is windows[-1]) and (not history or updates-history[-1]['updates']>=200)
            if due or (args.max_updates and updates>=args.max_updates):
                va=evaluate(model,tok,val)
                improved=va['macro_loss']<best-.003
                if improved:best=va['macro_loss'];stale=0;save_delta(model,out/'mixed_best.safetensors')
                else:stale+=1
                save_delta(model,out/'mixed_last.safetensors')
                entry=dict(epoch=epoch+1,updates=updates,validation=va,weighted_train_loss=loss_sum/weight_sum,
                    best=improved,seconds=elapsed_prior+time.perf_counter()-started,cuda_peak_mib=torch.cuda.max_memory_allocated()/2**20,
                    free_host_mib=psutil.virtual_memory().available/2**20)
                history.append(entry);write_json(out/'curve.json',dict(initial=initial,history=history))
                torch.save(dict(optimizer=opt.state_dict(),scheduler=scheduler.state_dict(),updates=updates,epoch=epoch,
                    rng=rng.getstate(),torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state(),
                    windows=[[r['meta']['record_id'] for r in w] for w in windows],next_window=window_idx+1),out/'optimizer_last.pt')
                print(json.dumps(dict(event='validation',**entry)),flush=True)
                if updates>=2*per_epoch and stale>=args.patience:break
            if args.max_updates and updates>=args.max_updates:
                break
        if (updates>=2*per_epoch and stale>=args.patience) or (args.max_updates and updates>=args.max_updates):break
    restore(model,out/'mixed_best.safetensors')
    full=evaluate(model,tok,rows['validation']);write_json(out/'trained_full_validation.json',full)
    # Freeze artifact before any answer tests.
    write_json(out/'selected.json',dict(checkpoint=str(out/'mixed_best.safetensors'),
        sha256=hashlib.sha256((out/'mixed_best.safetensors').read_bytes()).hexdigest(),
        selected=next(h for h in reversed(history) if h['best']),updates_executed=updates,
        seconds=elapsed_prior+time.perf_counter()-started,stop='patience' if stale>=args.patience else 'bounded update budget' if args.max_updates and updates>=args.max_updates else 'bounded epoch cap',full_validation=full))
    print(json.dumps(dict(event='training_finished',updates=updates,full_validation=full)),flush=True)


def finalize(args):
    """Freeze/assess the saved best checkpoint after an explicit early stop."""
    import torch
    torch.set_num_threads(4)
    model,tok,_=load(args.base,training=True)
    rows,manifest=read_data(args.data,tok)
    restore(model,args.out/'mixed_best.safetensors')
    full=evaluate(model,tok,rows['validation']);write_json(args.out/'trained_full_validation.json',full)
    shortcuts=defaultdict(list)
    with (args.data/'v1_validation.jsonl').open(encoding='utf8') as f:
        for r,packed_row in zip((json.loads(s) for s in f),rows['validation']):
            criteria=r['questions']['evidence']['criteria'];gold=r['gold']['evidence']['probabilities']
            largest=max(criteria,key=lambda k:criteria[k].count('P'))
            shortcuts[packed_row['meta']['source']].append(gold[largest]>0)
    heuristic={s:dict(n=len(v),accuracy=sum(v)/len(v)) for s,v in shortcuts.items()}
    write_json(args.out/'bundle_size_shortcut.json',dict(policy='Select option with most passage references, canonical-order tie break; no question/evidence content',sources=heuristic))
    curve=json.loads((args.out/'curve.json').read_text());best=next(h for h in reversed(curve['history']) if h['best'])
    stopped=json.loads((args.out/'user_stop.json').read_text())
    write_json(args.out/'selected.json',dict(checkpoint=str(args.out/'mixed_best.safetensors'),
        sha256=hashlib.sha256((args.out/'mixed_best.safetensors').read_bytes()).hexdigest(),selected=best,
        updates_executed_lower_bound=stopped['last_logged_update'],updates_executed=stopped['last_logged_update'],
        updates_executed_upper_bound=stopped['last_logged_update']+199,
        updates_preserved=json.loads((args.out/'curve.json').read_text())['history'][-1]['updates'],
        seconds=best['seconds'],stop='user requested after 100% curve choice accuracy',full_validation=full,
        shortcut=heuristic,stop_metadata=stopped))
    print(json.dumps(dict(event='finalized',full_validation=full,shortcut=heuristic)),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('--data',type=Path,default=DATA);ap.add_argument('--out',type=Path,default=OUT)
    ap.add_argument('--base',type=Path,default=OUT/'base');ap.add_argument('--epochs',type=int,default=6)
    ap.add_argument('--patience',type=int,default=3)
    ap.add_argument('--resume',action='store_true',help='Continue local last weights/optimizer and exact remaining windows.')
    ap.add_argument('--max-updates',type=int,default=3600,help='Bounded laptop budget; plateau may stop earlier.')
    ap.add_argument('--finalize',action='store_true',help='Assess and freeze the saved best after explicit stopping, without optimizer updates.')
    args=ap.parse_args()
    finalize(args) if args.finalize else train(args)
