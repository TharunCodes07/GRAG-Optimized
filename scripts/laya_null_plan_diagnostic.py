"""Diagnose why LAYA emits no plan on the 87/600 null-plan frozen questions.

The planner is a 13-way choice: 12 grounded candidate paths (schema-walk from
the bracketed seed entity) + a 'none' option. A null plan means the model
picked 'none'. This runs the pinned LAYA checkpoint over all null-plan
questions and records, per question:
  - n_candidates: grounded options the search presented (0-12)
  - out_relations: the seed entity's outgoing relations in the KB
  - p_none / top-2 option probabilities (confident abstain vs near-tie)
  - gold_in_options / gold_in_kb (post-hoc only; no signal leaves this script)
Aggregate splits nulls into:
  data_gap_zero_candidates     - search found no grounded options at all
  data_gap_gold_missing_in_kb  - gold relation not attached to the seed in KB
  model_abstained_despite_gold - gold path WAS a presented option (or KB-holds
                                 it) yet the model picked 'none'
  dev_split_no_gold            - dev nulls (no frozen gold reference)
Aims the fix: data gap -> better KB/candidate search; model gap -> planner
finetune or the deterministic phrase-fallback (capsule_technique_sweep's
plan_fallback arm).
Run in the torch-gpu env (RTX 4050 fits qwen2:1.5b bf16).
"""
from __future__ import annotations
import argparse
import gc
import hashlib
import json
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
LAYA_CACHE = Path(r'C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/'
                  r't3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup')
DATA_DEFAULT = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')
OUT_DEFAULT = ROOT / 'artifacts/cache/laya_null_plan_diagnostic.json'


def _plan_relations(gold, option_iter, kb, seed_ent):
    """Post-hoc only: was the gold path a presented option / does the KB hold
    every gold relation on the seed? gold is a list of [REL, DIR] pairs."""
    if not gold:
        return False, False
    # KB relations are lowercase; gold plans are uppercase - normalize.
    norm = lambda step: (str(step[0]).lower(), str(step[1]).lower())
    gold_sig = tuple(sorted(norm(g) for g in gold))
    in_options = any(
        o is not None and tuple(sorted(norm(s) for s in o)) == gold_sig
        for o in option_iter)
    adj = kb.adj.get(seed_ent, {})
    in_kb = all(norm(g) in adj for g in gold)
    return in_options, in_kb


def question_of(qid, data):
    """Reconstruct the frozen question text from its sample id (deterministic
    mirror of capsule_generation_ablation.samples())."""
    from capsule_generation_ablation import _find_metaqa_file
    m = re.match(r'metaqa:(\d)-hop:vanilla:(dev|test):(\d+)', qid)
    hop, split, idx = int(m.group(1)), m.group(2), int(m.group(3))
    lines = _find_metaqa_file(data, f'{hop}-hop', 'vanilla', f'qa_{split}.txt').read_text(encoding='utf8').splitlines()
    return lines[idx].split('\t')[0]


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--data', type=Path, default=DATA_DEFAULT)
    ap.add_argument('--out', type=Path, default=OUT_DEFAULT)
    ap.add_argument('--laya-cache', type=Path, default=LAYA_CACHE)
    args = ap.parse_args()

    import torch
    import laya_followup as followup
    from laya_followup import (NativeKB, make_request, masked, packed,
                               seed_of, SEED, KEYS)
    from src.adapters.datasets.metaqa import MetaQADatasetAdapter, MetaQADatasetConfig

    torch.set_num_threads(4)
    base = args.laya_cache / 'base'
    checkpoint = args.laya_cache / 'run' / 'adapter_best.safetensors'
    kb = NativeKB(next(args.data.rglob('kb.txt')), allow_repeated_relations=True)
    model, tok, _ = followup.load(base, training=False)
    followup.restore(model, checkpoint)
    followup.merge_adapters(model)
    model.to(dtype=torch.bfloat16).eval()

    plans = json.loads((ROOT / 'artifacts/cache/capsule_generation/plans.json').read_text())['rows']
    sams = {s['id']: s for s in json.loads(
        (ROOT / 'artifacts/cache/microsoft_graphrag/samples.json').read_text())}
    null_ids = sorted((i for i, v in plans.items() if not v.get('plan')),
                      key=lambda i: (':dev:' not in i, i))
    print(json.dumps(dict(event='start', null_total=len(null_ids))), flush=True)

    cat = Counter()
    out_rows = []
    for n, qid in enumerate(null_ids):
        row = sams.get(qid)
        gold = row['scoring_only_plan'] if row else None
        question = question_of(qid, args.data)
        seed_ent = seed_of(question)
        cands, _ = kb.candidates(question, seed_ent, limit=13)
        options = list(cands) + [None]
        order_seed = SEED + int(hashlib.sha256(question.encode()).hexdigest()[:8], 16)
        request, mapping = make_request(masked(question), cands, random.Random(order_seed))
        b = packed(tok, [request])
        device_args = [b[k].to('cuda') for k in KEYS]
        with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
            z, _ = model(*device_args)
        p = z[0].float().softmax(-1)
        labels = list(mapping)
        none_pos = [i for i, lab in enumerate(labels) if mapping[lab] is None][0]
        order = p.argsort(descending=True).tolist()
        p_none = float(p[none_pos])
        top1 = (mapping[labels[order[0]]], float(p[order[0]]))
        top2 = (mapping[labels[order[1]]], float(p[order[1]]))
        gold_in_options, gold_in_kb = _plan_relations(gold, mapping.values(), kb, seed_ent)
        out_relations = sorted({r.casefold() for (r, _d) in kb.adj.get(seed_ent, {})})
        del z, p, b, device_args
        gc.collect()
        if not gold:
            c = 'dev_split_no_gold'
        elif not cands:
            c = 'data_gap_zero_candidates'
        elif not gold_in_kb:
            c = 'data_gap_gold_missing_in_kb'
        elif gold_in_options:
            c = 'model_abstained_gold_in_options'
        else:
            c = 'model_abstained_gold_in_kb_not_presented'
        cat[c] += 1
        out_rows.append(dict(id=qid, split='dev' if ':dev:' in qid else 'test',
                             hop=qid.split(':')[1], category=c,
                             question=question, seed_entity=seed_ent,
                             out_relations=out_relations,
                             n_candidates=len(cands), p_none=round(p_none, 4),
                             argmax_none=top1[0] is None,
                             top1=[top1[0], round(top1[1], 4)], top2=[top2[0], round(top2[1], 4)],
                             gold_in_options=gold_in_options, gold_in_kb=gold_in_kb,
                             gold=gold))
        if (n + 1) % 20 == 0:
            print(json.dumps(dict(event='progress', done=n + 1, total=len(null_ids))), flush=True)

    result = dict(
        model='qwen2:1.5b + LAYA adapter_best (pinned cache)',
        null_questions=len(out_rows),
        category_counts=dict(cat),
        p_none_mean=round(sum(r['p_none'] for r in out_rows) / len(out_rows), 4) if out_rows else None,
        confident_none_abstain=sum(1 for r in out_rows if r['p_none'] > 0.5),
        near_tie_abstain=sum(1 for r in out_rows if 0 < r['p_none'] <= 0.5),
        zero_candidate_rows=sum(1 for r in out_rows if r['n_candidates'] == 0),
        rows=out_rows,
    )
    args.out.write_text(json.dumps(result, indent=1, default=str), encoding='utf8')
    print(json.dumps(dict(event='done', **{k: result[k] for k in
          ('category_counts', 'p_none_mean', 'confident_none_abstain',
           'near_tie_abstain', 'zero_candidate_rows')})), flush=True)


if __name__ == '__main__':
    main()
