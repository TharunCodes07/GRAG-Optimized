"""Opt-in follow-up: audited dynamic choices, convergence and CUDA INT8.

No production imports. All output is local; inputs and prior pilot are read-only.
Run prepare, sanity, train, precision sequentially. See the companion report.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import gc
import hashlib
import json
import math
from pathlib import Path
import random
import re
import time
import sys
import copy

from laya_path_pilot import (ROOT, NativeKB as PilotKB, make_request, write_json, stats,
                             MODEL_REVISION, SOURCE_REVISION, HELD_COMPOSITIONS,
                             packing_example)

SEED = 281126
DATA = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')
PRIOR = Path('C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/t3-9767d04d-67654d274cdf560e/artifacts/cache/laya')
OUT = ROOT / 'artifacts/cache/laya_followup/run'
KEYS = ('input_ids', 'attention_mask', 'marker_pos', 'marker_mask', 'qtype')


class NativeKB(PilotKB):
    """Match repository plan semantics: reuse entities, never the same fact.

    Like plan_paths, keep up to two distinct final-edge witnesses per endpoint.
    The prior pilot's set frontier lost fact identity and only removed the seed
    at the end. That both admitted inverse fact reuse and rejected valid loops
    using different relations. This opt-in executor preserves source line IDs.
    """
    def execute(self,seed,plan,max_edges=5000,allowed_lines=None):
        frontier={seed:[()]};touched=0;truncated=False
        for step in plan:
            after={}
            for node,witnesses in sorted(frontier.items()):
                for used in witnesses:
                    for target,line in self.adj.get(node,{}).get(tuple(step),()):
                        touched+=1
                        if touched>max_edges:truncated=True;break
                        if line in used or (allowed_lines is not None and line not in allowed_lines):continue
                        bucket=after.setdefault(target,[])
                        if len(bucket)<2 and all(w[-1]!=line for w in bucket):bucket.append((*used,line))
                    if truncated:break
                if truncated:break
            frontier=after
            if truncated:break
        return sorted(frontier),dict(edge_visits=touched,truncated=truncated)


def read_rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]


def seed_of(question):
    match = re.search(r'\[([^]]+)\]', question)
    return match.group(1) if match else ''


def masked(question):
    return re.sub(r'\[[^]]+\]', '[entity]', question)


def prepare(out, data):
    from src.adapters.datasets.metaqa import _find_metaqa_file
    from src.adapters.datasets.metaqa_schema import directed_relations
    kbpath = sorted(data.rglob('kb.txt'))[0]
    kb = NativeKB(kbpath, allow_repeated_relations=True)
    rng = random.Random(SEED)
    pools = defaultdict(list)
    sources = {}
    # TRAIN annotations only build supervision. Development annotations remain
    # in scoring metadata and are never passed to candidate generation.
    for split in ('train', 'dev'):
        for hop in (1, 2, 3):
            qp = _find_metaqa_file(data, f'{hop}-hop', 'vanilla', f'qa_{split}.txt')
            tp = _find_metaqa_file(data, f'{hop}-hop', f'qa_{split}_qtype.txt')
            assert qp and tp
            qlines, types = qp.read_text(encoding='utf8').splitlines(), tp.read_text(encoding='utf8').splitlines()
            assert len(qlines) == len(types)
            sources[str(qp)] = hashlib.sha256(qp.read_bytes()).hexdigest()
            sources[str(tp)] = hashlib.sha256(tp.read_bytes()).hexdigest()
            by_template = defaultdict(list)
            for i, (line, typ) in enumerate(zip(qlines, types)):
                question, answers = line.split('\t', 1)
                plan = tuple((r.lower(), d) for r, d in directed_relations(typ))
                if not plan or any(r not in kb.schema for r, _ in plan):
                    continue
                by_template[(plan, masked(question))].append((i, question, answers.split('|')))
            for (plan, template), examples in sorted(by_template.items()):
                is_composition = any(plan[j:j+2] in HELD_COMPOSITIONS for j in range(len(plan)-1))
                # Template split depends only on TRAIN template text, never dev performance.
                template_held = int(hashlib.sha256(template.encode()).hexdigest()[:8], 16) % 5 == 0
                rng.shuffle(examples)
                for i, question, answers in examples[:60 if split == 'train' else 8]:
                    seed = seed_of(question)
                    group = 'natural_dev' if split == 'dev' else ('composition' if is_composition else
                        'template' if template_held else 'validation' if int(hashlib.sha256(seed.encode()).hexdigest()[:8],16)%5==0 else 'train')
                    pools[group].append(dict(metadata=dict(id=f'metaqa:{hop}-hop:vanilla:{split}:{i}', seed=seed,
                        original_question=question, template=template, plan=plan,
                        answers=answers, source=str(qp), line=i)))
    limits = dict(train=1280, validation=192, template=128, composition=128, natural_dev=90)
    groups = {}
    for group, limit in limits.items():
        # Balance across directed paths, rather than contiguous dataset order.
        buckets = defaultdict(list)
        for row in pools[group]:
            buckets[str(row['metadata']['plan'])].append(row)
        for rows in buckets.values(): rng.shuffle(rows)
        selected = []
        while len(selected) < limit and any(buckets.values()):
            for key in sorted(buckets):
                if buckets[key] and len(selected) < limit:
                    selected.append(buckets[key].pop())
        for row in selected:
            meta=row['metadata']; question=meta['original_question'];seed=meta['seed']
            candidates,counts=kb.candidates(question,seed,limit=13)
            target_set={a.casefold() for a in meta['answers']}
            equivalent=[p for p in candidates if {a.casefold() for a in kb.execute(seed,p)[0]}==target_set]
            # TRAIN path annotations supervise semantics, even when bounded
            # execution disagrees with an annotated answer set. Do not turn a
            # present annotated path into a false 'none' label. Alternative
            # exact-answer paths also receive valid labels (multi-positive CE).
            canonical=tuple(tuple(s) for s in meta['plan'])
            valid=list(dict.fromkeys(([canonical] if canonical in candidates else [])+equivalent))
            request,mapping=make_request(masked(question),candidates,rng)
            labels=[k for k,p in mapping.items() if p in valid] if valid else [k for k,p in mapping.items() if p is None]
            row.update(request)
            row['gold']={'path':{'probabilities':{k:float(k in labels)/len(labels) for k in mapping}}}
            if canonical in candidates:
                assert next(k for k,p in mapping.items() if p==canonical) in labels
            meta.update(candidate_map=mapping,valid_labels=labels,candidate_recall=bool(valid),exact_answer_candidate_recall=bool(equivalent),
                        canonical_plan_present=tuple(meta['plan']) in candidates,**counts)
        print(json.dumps(dict(event='prepared',group=group,n=len(selected))),flush=True)
        groups[group] = selected
        (out / f'{group}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in selected), encoding='utf8')
    # Add omission training AFTER splitting. Remove every equivalent correct
    # option; none is a real choice, distinct from the unsupervised action head.
    for group in ('train', 'validation'):
        rows = groups[group]
        for row in rows[::5]:
            meta = row['metadata']
            if not meta['candidate_recall']: continue
            labels = meta['valid_labels']
            for k in labels:
                del row['questions']['path']['criteria'][k]
                del meta['candidate_map'][k]
            none = next(k for k,p in meta['candidate_map'].items() if p is None)
            meta.update(valid_labels=[none], deliberate_omission=True)
            row['gold']['path']['probabilities'] = {k:float(k==none) for k in meta['candidate_map']}
        (out/f'{group}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    manifest = dict(seed=SEED, kb=str(kbpath), kb_sha256=kb.sha256, sources=sources,
        limit=13, inverse_repeats=True, model_revision=MODEL_REVISION, source_revision=SOURCE_REVISION,
        groups={g:dict(n=len(rows), candidate_recall=sum(r['metadata']['candidate_recall'] for r in rows)/len(rows),
            exact_answer_candidate_recall=sum(r['metadata']['exact_answer_candidate_recall'] for r in rows)/len(rows),
            canonical_recall=sum(r['metadata']['canonical_plan_present'] for r in rows)/len(rows),
            none_targets=sum(all(r['metadata']['candidate_map'][k] is None for k in r['metadata']['valid_labels']) for r in rows),
            templates=len({r['metadata']['template'] for r in rows}), paths=len({str(r['metadata']['plan']) for r in rows})) for g, rows in groups.items()})
    assert not {r['metadata']['template'] for r in groups['train']} & {r['metadata']['template'] for r in groups['template']}
    assert not {r['metadata']['seed'] for r in groups['train']} & {r['metadata']['seed'] for r in groups['validation']}
    write_json(out/'manifest.json',manifest)
    print(json.dumps(manifest['groups']),flush=True)


def load(base,training=True):
    import torch
    from laya.train import load_checkpoint
    started=time.perf_counter()
    # load_checkpoint repairs tokenizer configs; copy small files first so the
    # reuse location remains strictly read-only, including library side effects.
    model, tok, cfg = load_checkpoint(str(base))
    model.encoder.config.reference_compile = False
    model.encoder.set_attn_implementation('sdpa')
    model.to('cuda')
    if training:model.encoder.to(dtype=torch.bfloat16)
    model.followup_load_seconds=time.perf_counter()-started
    print(json.dumps(dict(event='loaded',seconds=model.followup_load_seconds)),flush=True)
    return model.eval(), tok, cfg


def packed(tok, rows, shuffle=None):
    from laya.train import items_from_rows, encode_item, draw_option_order
    from laya.common import collate_items
    rows=[r if 'gold' in r or 'expected' in r else dict(r,gold={'path':{'probabilities':{k:1/len(r['questions']['path']['criteria']) for k in r['questions']['path']['criteria']}}}) for r in rows]
    items, skipped = items_from_rows(tok, rows, 512, 384)
    assert len(items) == len(rows) and not skipped, skipped
    encoded = [encode_item(tok,it,512,384,draw_option_order(it,shuffle,('choice',)) if shuffle else None) for it in items]
    return collate_items([encoded],tok.pad_token_id)


def forward(model, batch, detach=False):
    import torch
    with torch.autocast('cuda',dtype=torch.bfloat16):
        logits, _ = model(*(batch[k].to('cuda') for k in KEYS),detach_encoder=detach)
    return logits.float()


def evaluate(model,tok,rows):
    import torch
    result=[]
    model.eval()
    with torch.inference_mode():
        for start in range(0,len(rows),4):
            chunk=rows[start:start+4]
            b=packed(tok,chunk)
            logits=forward(model,b)
            p=logits.softmax(-1).cpu()
            for j,row in enumerate(chunk):
                labels=list(row['questions']['path']['criteria'])
                pred=labels[int(p[j].argmax())]
                correct=pred in row['metadata']['valid_labels']
                target=b['target'][j]
                loss=float(-(target*p[j].clamp_min(1e-9).log()).sum())
                none=next(k for k,v in row['metadata']['candidate_map'].items() if v is None)
                result.append(dict(correct=correct,loss=loss,confidence=float(p[j].max()),abstained=pred==none,
                    none_target=none in row['metadata']['valid_labels']))
    return dict(n=len(result),accuracy=sum(r['correct'] for r in result)/len(result),
        loss=sum(r['loss'] for r in result)/len(result),
        abstention_accuracy=sum(r['correct'] for r in result if r['none_target'])/max(1,sum(r['none_target'] for r in result)),
        mean_confidence=sum(r['confidence'] for r in result)/len(result))


def fixture_transfer(model,tok,out,name):
    result={}
    for schema in ('library','organization'):
        path=PRIOR/'run/fixtures'/f'{schema}_dev.jsonl'
        if not path.exists():continue
        rows=read_rows(path)
        for row in rows:row['metadata']['valid_labels']=[row['expected']['path']]
        result[schema]=evaluate(model,tok,rows)
    write_json(out/f'{name}_fixture_transfer.json',result)


def attach_adapters(model,rank=8):
    """LoRA W + (alpha/r) B A, zero B initially; reader weights stay frozen.

    Kept local to this experiment, avoiding changes to shared Transformers or
    production model APIs. Only Linear projections inside ModernBERT adapt.
    """
    import torch
    import torch.nn.functional as F
    if getattr(model,'followup_adapters',False):return
    class AdapterLinear(torch.nn.Linear):
        def __init__(self,base):
            torch.nn.Module.__init__(self)
            self.in_features,self.out_features=base.in_features,base.out_features
            self.weight,self.bias=base.weight,base.bias
            self.lora_A=torch.nn.Parameter(torch.empty(rank,base.in_features,device=base.weight.device,dtype=torch.float32))
            self.lora_B=torch.nn.Parameter(torch.zeros(base.out_features,rank,device=base.weight.device,dtype=torch.float32))
            torch.nn.init.kaiming_uniform_(self.lora_A,a=math.sqrt(5))
            self.scale=2.
        def forward(self,x):
            return F.linear(x,self.weight,self.bias)+F.linear(F.linear(x,self.lora_A),self.lora_B)*self.scale
    def visit(parent):
        for name,child in list(parent.named_children()):
            if type(child) is torch.nn.Linear:setattr(parent,name,AdapterLinear(child))
            else:visit(child)
    visit(model.encoder);model.followup_adapters=True


def merge_adapters(model):
    import torch
    def visit(parent):
        for name,child in list(parent.named_children()):
            if hasattr(child,'lora_A'):
                dense=torch.nn.Linear(child.in_features,child.out_features,bias=child.bias is not None,device=child.weight.device,dtype=torch.float32)
                with torch.no_grad():
                    dense.weight.copy_(child.weight.float()+child.scale*(child.lora_B.float()@child.lora_A.float()))
                    if child.bias is not None:dense.bias.copy_(child.bias.float())
                setattr(parent,name,dense)
            else:visit(child)
    visit(model.encoder);model.followup_adapters=False


def checked_merge(model,tok,rows):
    import torch
    batch=packed(tok,rows[:2]);args=[batch[k].to('cuda') for k in KEYS]
    model.eval()
    with torch.inference_mode():before=model(*args)[0].detach().cpu()
    merge_adapters(model)
    with torch.inference_mode():after=model(*args)[0].detach().cpu()
    torch.testing.assert_close(before,after,rtol=1e-3,atol=1e-3)
    return dict(n=2,max_abs_logit_difference=float((before-after).abs().max()),
        prediction_agreement=float((before.argmax(-1)==after.argmax(-1)).float().mean()))


def audit(model,tok,rows,out):
    import torch
    import numpy as np
    from types import SimpleNamespace
    from laya.common import build_sequence, QTYPES
    from laya.train import to_internal,items_from_rows,encode_item
    from laya.agent import Agent
    examples=[]
    for row in rows:
        q=to_internal('path',row['questions']['path'])
        ids,markers,opt,trunc=build_sequence(tok,row['state'],q,512,384,return_stats=True,return_truncation_stats=True)
        assert len(set(markers))==len(markers) and opt['options_distinct']==opt['options'] and not trunc['truncated']
        items,skipped=items_from_rows(tok,[row],512,384);assert not skipped
        base=encode_item(tok,items[0],512,384)
        assert base['ids']==ids and base['markers']==markers
        perm=list(reversed(range(len(markers))))
        swapped=encode_item(tok,items[0],512,384,perm)
        assert swapped['target']==[items[0]['target'][j] for j in perm]
        if len(examples)<2:examples.append(dict(state=row['state'],decoded=tok.decode(ids),markers=markers,option_stats=opt,truncation=trunc))
    row=rows[0];b=packed(tok,[row]);model.eval()
    with torch.inference_mode(): z=forward(model,b).cpu().numpy()
    internal={'path':to_internal('path',row['questions']['path'])}
    # Exercise the actual SDK choice decoder, without constructing a second model.
    agent=SimpleNamespace(temperature=[1.,1.,1.],temperature_by_options={},lang_temperatures={},binning_map=None)
    decoded=Agent._decode_answers(agent,z,np.array([[.5,.5]]),[dict(markers=list(range(z.shape[1])))],['path'],internal,0)
    assert decoded['path']['choice']==list(row['questions']['path']['criteria'])[int(z[0].argmax())]
    write_json(out/'packing_audit.json',dict(checked=len(rows),train_inference_token_ids_equal=True,
        reversed_targets_equal=True,sdk_choice_decoder_equal=True,examples=examples,
        action_head='Not supervised by soft-CE; ignored. none is a dynamic option, not the action-head escalation signal.'))


def calibration(model,tok,rows,temperature=None):
    import torch
    import numpy as np
    records=[]
    with torch.inference_mode(),torch.autocast('cuda',dtype=torch.float16):
        for row in rows:
            b=packed(tok,[row]);z,_=model(*(b[k].to('cuda') for k in KEYS))
            records.append((z[0].float().cpu().numpy(),b['target'][0].numpy()))
    def metrics(t):
        losses=[];conf=[];correct=[];brier=[]
        for z,target in records:
            p=np.exp((z-z.max())/t);p/=p.sum()
            losses.append(float(-(target*np.log(np.maximum(p,1e-12))).sum()))
            conf.append(float(p.max()));correct.append(bool(target[p.argmax()]>0))
            brier.append(float(((p-target)**2).sum()))
        ece=0.
        for low in np.arange(0,1,.1):
            ix=[j for j,c in enumerate(conf) if low<=c<low+.1+1e-9]
            if ix:ece+=len(ix)/len(conf)*abs(np.mean([conf[j] for j in ix])-np.mean([correct[j] for j in ix]))
        return dict(loss=float(np.mean(losses)),ece=float(ece),brier=float(np.mean(brier)),accuracy=float(np.mean(correct)),mean_confidence=float(np.mean(conf)))
    fitted=temperature if temperature is not None else min(np.geomspace(.1,10,81),key=lambda t:metrics(t)['loss'])
    return dict(temperature=float(fitted),raw=metrics(1.),calibrated=metrics(fitted))


def save_delta(model,path):
    from safetensors.torch import save_file
    trainable={n for n,p in model.named_parameters() if p.requires_grad}
    save_file({k:v.detach().cpu().contiguous() for k,v in model.state_dict().items()
               if not k.startswith('encoder.') or k in trainable},str(path))


def restore(model,path):
    from safetensors.torch import load_file
    import torch
    weights=load_file(str(path))
    # Earlier local head exports included two frozen reader layers. They carry
    # no learned delta; use the pinned reader and the selected resident dtype.
    if path.name.startswith('head_'):weights={k:v for k,v in weights.items() if not k.startswith('encoder.')}
    if any('lora_' in k for k in weights):attach_adapters(model)
    # Avoid rounding a trained top-layer delta to the frozen BF16 reader dtype
    # before the selected inference precision is applied.
    for name,module in model.encoder.named_modules():
        if any(k.startswith(f'encoder.{name}.') for k in weights) and name.startswith(('layers.26','layers.27')):
            module.to(dtype=torch.float32)
    missing,unexpected=model.load_state_dict(weights,strict=False)
    assert not unexpected and all(k.startswith('encoder.') for k in missing)


def train(model,tok,rows,val,out,name,epochs,lr,top=0,patience=4,adapters=False,micro_batch=4):
    import torch
    import psutil
    from laya.train import soft_ce_loss
    rng=random.Random(SEED)
    if adapters:
        attach_adapters(model)
        model.encoder.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    for p in model.parameters():p.requires_grad_(False)
    for n,p in model.named_parameters():
        if not n.startswith('encoder.') or (adapters and 'lora_' in n) or (top and n.startswith(tuple(f'encoder.layers.{i}.' for i in range(len(model.encoder.layers)-top,len(model.encoder.layers))))):
            p.data=p.data.float()
            p.requires_grad_(True)
    head=[p for n,p in model.named_parameters() if p.requires_grad and not n.startswith('encoder.')]
    enc=[p for n,p in model.named_parameters() if p.requires_grad and n.startswith('encoder.')]
    frozen_sample={n:p.detach().flatten()[:16].cpu().clone() for n,p in model.named_parameters() if not p.requires_grad}
    trained_sample={n:p.detach().flatten()[:16].cpu().clone() for n,p in model.named_parameters() if p.requires_grad}
    opt=torch.optim.AdamW([dict(params=head,lr=lr)]+([dict(params=enc,lr=1e-4 if adapters else 1e-5)] if enc else []),weight_decay=.01)
    per_epoch=math.ceil(len(rows)/8)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=epochs*per_epoch,eta_min=1e-6)
    history=[];best=math.inf; stale=0;updates=0; t=time.perf_counter()
    target_entropy=sum(-sum(p*math.log(p) for p in r.get('gold',{}).get('path',{}).get('probabilities',{}).values() if p>0) for r in val)/len(val)
    torch.cuda.reset_peak_memory_stats()
    initial=evaluate(model,tok,val)
    write_json(out/f'{name}_initial.json',initial)
    gradient_audit={}
    for epoch in range(epochs):
        order=list(rows);rng.shuffle(order)
        model.train();model.encoder.eval()
        # Enable checkpointed encoder execution for adapters. The reader has
        # zero dropout, so this changes memory use rather than regularization.
        if adapters:model.encoder.train()
        loss_sum=0
        for start in range(0,len(order),8):
            opt.zero_grad(set_to_none=True)
            window=order[start:start+8]
            for offset in range(0,len(window),micro_batch):
                chunk=window[offset:offset+micro_batch]
                b=packed(tok,chunk,rng)
                z=forward(model,b,detach=not (top or adapters))
                loss=soft_ce_loss(z,b['target'].to('cuda'),b['marker_mask'].to('cuda'))
                assert torch.isfinite(loss), 'nonfinite training loss'
                (loss*len(chunk)/len(window)).backward()
                loss_sum+=float(loss.detach())*len(chunk)
            if not gradient_audit:
                gradient_audit={n:dict(norm=float(p.grad.norm()),finite=bool(p.grad.isfinite().all())) for n,p in model.named_parameters() if p.grad is not None and (n.startswith('scorer.') or n.endswith('linear1.weight') or n.endswith('Wqkv.weight') or n.endswith('lora_B'))}
                assert gradient_audit and all(v['finite'] for v in gradient_audit.values())
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.)
            opt.step();sched.step();updates+=1
        tr=evaluate(model,tok,rows[:128] if not name.startswith('sanity') else rows)
        va=evaluate(model,tok,val)
        record=dict(epoch=epoch+1,updates=updates,online_train_loss=loss_sum/len(rows),train_probe=tr,validation=va,
            lr=sched.get_last_lr(),seconds=time.perf_counter()-t,
            cuda_peak_mib=torch.cuda.max_memory_allocated()/2**20,free_host_mib=psutil.virtual_memory().available/2**20)
        history.append(record)
        improved=va['loss']<best-.002
        record['saved_best']=improved
        if improved:best=va['loss'];stale=0;save_delta(model,out/f'{name}_best.safetensors')
        else:stale+=1
        save_delta(model,out/f'{name}_last.safetensors')
        frozen_unchanged=all(torch.equal(before,dict(model.named_parameters())[n].detach().flatten()[:16].cpu()) for n,before in frozen_sample.items())
        assert frozen_unchanged
        changes={n:float((before-dict(model.named_parameters())[n].detach().flatten()[:16].cpu()).abs().max()) for n,before in trained_sample.items() if n in ('scorer.1.weight','encoder.layers.26.attn.Wqkv.weight','encoder.layers.27.attn.Wqkv.weight')}
        write_json(out/f'{name}_curve.json',dict(initial=initial,history=history,gradient_audit=gradient_audit,
            validation_target_entropy=target_entropy,
            sampled_frozen_weights_unchanged=frozen_unchanged,sampled_weight_max_changes=changes,
            config=dict(epochs=epochs,train_items=len(rows),validation_items=len(val),head_lr=lr,encoder_lr=1e-4 if adapters else 1e-5 if top else 0,top_layers=top,adapters=adapters,adapter_rank=8 if adapters else None,effective_batch=8,
                        micro_batch=micro_batch,seed=SEED,patience=patience,loss='soft-ce',scheduler='cosine',trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad))))
        print(json.dumps(dict(event=name,**record)),flush=True)
        if name.startswith('sanity') and va['accuracy']==1. and va['loss']<target_entropy+.12: break
        if not name.startswith('sanity') and epoch>=7 and stale>=patience:break
    write_json(out/f'{name}_last_evaluation.json',dict(train=evaluate(model,tok,rows),validation=evaluate(model,tok,val)))
    restore(model,out/f'{name}_best.safetensors')
    return history


def quantize_encoder(model):
    import torch
    import bitsandbytes as bnb
    names=[]
    def visit(parent,prefix):
        for name,child in list(parent.named_children()):
            full=f'{prefix}.{name}'
            if type(child) is torch.nn.Linear:
                q=bnb.nn.Linear8bitLt(child.in_features,child.out_features,bias=child.bias is not None,
                                     has_fp16_weights=False,threshold=6.)
                q.weight=bnb.nn.Int8Params(child.weight.detach().half().cpu(),requires_grad=False,has_fp16_weights=False)
                if child.bias is not None:q.bias=torch.nn.Parameter(child.bias.detach().half().cpu(),requires_grad=False)
                setattr(parent,name,q.to('cuda'));names.append(full)
            else:visit(child,full)
    visit(model.encoder,'encoder')
    return names


def runtime(model,tok,rows,kb,precision,repeat):
    import torch
    result=[]
    for index,row in enumerate(rows):
        t=time.perf_counter();cpu=time.process_time()
        q=row['metadata']['original_question'];seed=seed_of(q)
        candidates,counts=kb.candidates(q,seed,limit=13)
        req,mapping=make_request(masked(q),candidates,random.Random(SEED+index))
        ct=time.perf_counter()
        b=packed(tok,[req]);args=[b[k].to('cuda') for k in KEYS]
        torch.cuda.synchronize();pt=time.perf_counter()
        with torch.inference_mode(), torch.autocast('cuda',dtype=torch.float16 if precision in ('fp16','int8','reference') else torch.bfloat16):
            z,_=model(*args)
        torch.cuda.synchronize();it=time.perf_counter()
        p=z[0].float().softmax(-1);choice=list(mapping)[int(p.argmax())];plan=mapping[choice]
        endpoints,work=kb.execute(seed,plan) if plan else ([],dict(edge_visits=0,truncated=False))
        done=time.perf_counter();cpu_ms=(time.process_time()-cpu)*1000
        # annotations first consulted after complete execution and clocks
        from laya_native_dev_gate import score
        gold=row['metadata']['answers']
        ceiling=max((score(kb.execute(seed,path)[0],gold)['f1'] for path in candidates),default=0)
        result.append(dict(id=row['metadata']['id'],precision=precision,repeat=repeat,chosen=plan,
            total_ms=(done-t)*1000,candidate_ms=(ct-t)*1000,packing_ms=(pt-ct)*1000,inference_ms=(it-pt)*1000,
            execution_ms=(done-it)*1000,cpu_ms=cpu_ms,
            tokens=int(b['attention_mask'].sum()),forward_calls=1,fallback_calls=0,llm_calls=0,
            confidence=float(p.max()),abstained=plan is None,ceiling_f1=ceiling,
            **score(endpoints,gold),**work,**counts))
    return result


def cheap_controls(out):
    from src.optimized_grag.models.relation_plan import RelationPlanModel
    from laya_path_pilot import lexical_score
    from laya_native_dev_gate import score
    planner=RelationPlanModel(ROOT/'artifacts/models/relation_plan_v6')
    kb=NativeKB(Path(json.loads((out/'manifest.json').read_text())['kb']),allow_repeated_relations=True)
    rows=read_rows(out/'natural_dev.jsonl');result={}
    for mode in ('specialist','lexical'):
        measured=[]
        for row in rows:
            question=row['metadata']['original_question'];seed=seed_of(question)
            t=time.perf_counter();cpu=time.process_time()
            if mode=='specialist':
                predicted=planner.predict(question,1)
                plan=tuple((r.lower(),d) for r,d in predicted[0][0]) if predicted else None
            else:
                candidates,_=kb.candidates(question,seed,limit=13)
                plan=max(candidates,key=lambda p:lexical_score(question,p),default=None)
            endpoints,work=kb.execute(seed,plan) if plan else ([],dict(edge_visits=0,truncated=False))
            total_ms=(time.perf_counter()-t)*1000;cpu_ms=(time.process_time()-cpu)*1000
            measured.append(dict(total_ms=total_ms,cpu_ms=cpu_ms,**score(endpoints,row['metadata']['answers']),**work))
        result[mode]=dict(n=len(rows),em=sum(r['em'] for r in measured)/len(rows),f1=sum(r['f1'] for r in measured)/len(rows),
            **{k:stats([r[k] for r in measured]) for k in ('total_ms','cpu_ms','edge_visits')})
    write_json(out/'cheap_controls.json',result)


def main():
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('--stage',choices=('prepare','controls','assess','sanity','sanity-top','sanity-signal','sanity-adapter','train','top','adapter','probe','precision'),required=True)
    ap.add_argument('--out',type=Path,default=OUT)
    ap.add_argument('--data',type=Path,default=DATA)
    ap.add_argument('--base',type=Path,default=ROOT/'artifacts/cache/laya_followup/base')
    ap.add_argument('--init',type=Path,help='Continue from a saved experimental delta; optimizer/scheduler restart explicitly.')
    ap.add_argument('--epochs',type=int,help='Override the rung cap; epoch validation/early stopping still apply.')
    ap.add_argument('--micro-batch',type=int,choices=(1,2,4,8),default=4)
    ap.add_argument('--wiki-train',action='store_true',help='Adapter rung only: add separately audited 2Wiki TRAIN fact-walk decisions.')
    ap.add_argument('--skip-quant',action='store_true',help='Measure floating controls only; retain earlier quantization probes separately.')
    args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    if args.stage=='prepare':prepare(out,args.data);return
    if args.stage=='controls':cheap_controls(out);return
    import torch
    import psutil
    import importlib.metadata as md
    import platform
    torch.set_num_threads(4);torch.manual_seed(SEED)
    write_json(out/'environment.json',dict(python=sys.version,platform=platform.platform(),
        gpu=torch.cuda.get_device_name(),cuda=torch.version.cuda,
        packages={n:md.version(n) for n in ('torch','transformers','laya','bitsandbytes','Pillow','safetensors')},
        resident_training='BF16 frozen encoder, FP32 trainable head/top layers, CUDA BF16 autocast, SDPA',
        model_revision=MODEL_REVISION,source_revision=SOURCE_REVISION))
    model,tok,cfg=load(args.base,training=args.stage not in ('probe','precision'))
    if args.init:restore(model,args.init)
    try:
        groups={g:read_rows(out/f'{g}.jsonl') for g in ('train','validation','template','composition','natural_dev')}
        for group in ('wiki_train','wiki_validation'):
            if (out/f'{group}.jsonl').exists():groups[group]=read_rows(out/f'{group}.jsonl')
        if args.stage=='probe':audit(model,tok,[r for rs in groups.values() for r in rs[:32]],out)
        if args.stage=='assess':
            assert args.init is not None,'assess needs --init'
            write_json(out/f'{args.init.stem}_evaluation.json',{g:evaluate(model,tok,rows) for g,rows in groups.items()})
        elif args.stage.startswith('sanity'):
            # Stratified, actual natural choices including missing-option cases.
            rows=copy.deepcopy(groups['train'][:32])
            if args.stage=='sanity-signal':
                for row in rows:
                    label=row['metadata']['valid_labels'][0]
                    text=row['questions']['path']['criteria'][label]
                    row['state']=f'Diagnostic label signal. Select exactly this supplied option: {text}. Original question: '+row['state']
                    row['gold']['path']['probabilities']={k:float(k==label) for k in row['questions']['path']['criteria']}
                    row['metadata']['valid_labels']=[label]
            audit(model,tok,[r for rs in groups.values() for r in rs[:32]],out)
            if args.stage=='sanity-top' and (out/'sanity_best.safetensors').exists():restore(model,out/'sanity_best.safetensors')
            name=args.stage.replace('-','_')
            write_json(out/f'{name}_run.json',dict(stage=args.stage,init=str(args.init) if args.init else None,
                init_sha256=hashlib.sha256(args.init.read_bytes()).hexdigest() if args.init else None,
                train_sha256=hashlib.sha256((out/'train.jsonl').read_bytes()).hexdigest(),optimizer_restart=True))
            train(model,tok,rows,rows,out,name,args.epochs or 120,1e-4 if args.stage=='sanity-top' else 3e-4,
                  top=2 if args.stage=='sanity-top' else 0,adapters=args.stage in ('sanity-adapter','sanity-signal'),micro_batch=args.micro_batch)
        elif args.stage in ('train','top','adapter'):
            if args.stage in ('top','adapter'):restore(model,out/'head_best.safetensors')
            name=args.stage if args.stage!='train' else 'head'
            if args.stage=='train':
                write_json(out/'pretrained_evaluation.json',{g:evaluate(model,tok,rows) for g,rows in groups.items()})
                fixture_transfer(model,tok,out,'pretrained')
            if args.stage=='adapter' and args.wiki_train:
                assert 'wiki_train' in groups and 'wiki_validation' in groups
                write_json(out/'head_wiki_control.json',{g:evaluate(model,tok,groups[g]) for g in ('wiki_train','wiki_validation')})
            write_json(out/f'{name}_run.json',dict(stage=args.stage,init=str(args.init) if args.init else 'head_best' if args.stage in ('top','adapter') else None,
                train_sha256=hashlib.sha256((out/'train.jsonl').read_bytes()).hexdigest(),validation_sha256=hashlib.sha256((out/'validation.jsonl').read_bytes()).hexdigest(),optimizer_restart=True))
            training_rows=groups['train']+(groups['wiki_train'] if args.stage=='adapter' and args.wiki_train else [])
            train(model,tok,training_rows,groups['validation'],out,name,args.epochs or (8 if name=='top' else 12 if name=='adapter' else 16),
                  1e-4 if name=='top' else 3e-4,top=2 if name=='top' else 0,adapters=name=='adapter',micro_batch=args.micro_batch)
            write_json(out/f'{name}_evaluation.json',{g:evaluate(model,tok,rows) for g,rows in groups.items()})
            fixture_transfer(model,tok,out,name)
        else:
            best='pretrained' if args.stage=='probe' else 'head'
            if args.stage!='probe':
                candidates=[n for n in ('head','top','adapter') if (out/f'{n}_evaluation.json').exists()]
                best=min(candidates,key=lambda n:json.loads((out/f'{n}_evaluation.json').read_text())['validation']['loss'])
            if best!='pretrained':restore(model,out/f'{best}_best.safetensors')
            if getattr(model,'followup_adapters',False):
                write_json(out/'merge_audit.json',checked_merge(model,tok,groups['validation']))
            manifest=json.loads((out/'manifest.json').read_text())
            kb=NativeKB(Path(manifest['kb']),allow_repeated_relations=True)
            records=[];resources={};calibrations={}
            # ABBA serial controls; no two model copies resident at once.
            modes=('reference','fp16','bf16','bf16','fp16','reference','fp16') if args.skip_quant else ('reference','fp16','bf16','bf16','fp16','reference','int8','int8','fp16')
            for round_index,mode in enumerate(modes):
                # Reload exact checkpoint for EVERY condition. Casting BF16 back
                # to FP32 would not recover the original weights.
                if round_index:
                    del model;gc.collect();torch.cuda.empty_cache()
                    model,tok,cfg=load(args.base,training=False)
                    if best!='pretrained':restore(model,out/f'{best}_best.safetensors')
                    if getattr(model,'followup_adapters',False):merge_adapters(model)
                if mode=='reference':model.float()
                elif mode=='int8':
                    model.half();quant_t=time.perf_counter()
                    resources['quantized_layers']=quantize_encoder(model)
                    torch.cuda.synchronize();resources['quantize_seconds']=time.perf_counter()-quant_t
                elif mode!='int8':model.to(dtype=torch.float16 if mode=='fp16' else torch.bfloat16)
                model.eval()
                torch.cuda.empty_cache()
                if mode in ('fp16','int8') and mode not in calibrations:
                    calibrations[mode]=calibration(model,tok,groups['validation'],
                        calibrations.get('fp16',{}).get('temperature') if mode=='int8' else None)
                runtime(model,tok,groups['natural_dev'][:4],kb,mode,-1)
                if mode=='fp16' and 'attention_operators' not in resources:
                    # Dispatch operator names identify the selected SDPA path;
                    # no CUPTI kernel-time/FLOP claim is made.
                    with torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU]) as prof:
                        runtime(model,tok,groups['natural_dev'][:1],kb,mode,-1)
                    resources['attention_operators']=[e.key for e in prof.key_averages() if 'scaled_dot_product' in e.key]
                torch.cuda.reset_peak_memory_stats()
                rows=runtime(model,tok,groups['natural_dev'],kb,mode,len(records)//90)
                records+=rows
                resources[mode]=dict(parameter_bytes=sum(p.numel()*p.element_size() for p in model.parameters()),
                    peak_cuda_mib=torch.cuda.max_memory_allocated()/2**20,reserved_cuda_mib=torch.cuda.max_memory_reserved()/2**20,
                    free_host_mib=psutil.virtual_memory().available/2**20,rss_mib=psutil.Process().memory_info().rss/2**20)
                if mode=='int8':
                    import bitsandbytes as bnb
                    resources[mode]['active_int8_layers']=sum(isinstance(m,bnb.nn.Linear8bitLt) and m.weight.dtype==torch.int8 and m.state.CB is not None for m in model.modules())
                    resources[mode]['scale_bytes']=sum(m.state.SCB.numel()*m.state.SCB.element_size() for m in model.modules() if isinstance(m,bnb.nn.Linear8bitLt) and m.state.SCB is not None)
                    resources[mode]['reload_method']='Load pinned float base + same trained delta, then quantize encoder Linear modules on CUDA; quantized checkpoint serialization not benchmarked.'
                label='probe' if args.stage=='probe' else 'precision'
                (out/f'{label}_rows.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records),encoding='utf8')
                summary={m:dict(n=len(rr),em=sum(r['em'] for r in rr)/len(rr),f1=sum(r['f1'] for r in rr)/len(rr),
                    abstained=sum(r['abstained'] for r in rr)/len(rr),mean_confidence=sum(r['confidence'] for r in rr)/len(rr),
                    ceiling_f1=sum(r['ceiling_f1'] for r in rr)/len(rr),
                    **{k:stats([r[k] for r in rr]) for k in ('total_ms','cpu_ms','candidate_ms','packing_ms','inference_ms','execution_ms','edge_visits','tokens')})
                    for m in {r['precision'] for r in records} if (rr:=[r for r in records if r['precision']==m])}
                floating=[m for m in ('fp16','bf16') if m in summary]
                recommended=min(floating,key=lambda m:(-round(summary[m]['f1'],8),summary[m]['total_ms']['p50'])) if floating else 'fp16'
                write_json(out/f'{label}.json',dict(best_checkpoint=best,resources=resources,conditions=summary,calibration=calibrations,
                    recommended_float=recommended,float_selection='Natural DEV symbolic F1; ties use complete-query median. Frozen before matched test QA.',
                    quantization_skipped=args.skip_quant,skip_reason='User requested stopping slower quantization and prioritizing data quality.' if args.skip_quant else None))
                print(json.dumps(dict(event='precision',mode=mode,summary=summary[mode],resources=resources[mode])),flush=True)
    finally:
        del model;gc.collect();torch.cuda.empty_cache()
        print(json.dumps(dict(event='unloaded',cuda_allocated_mib=torch.cuda.memory_allocated()/2**20)),flush=True)


if __name__=='__main__':main()
