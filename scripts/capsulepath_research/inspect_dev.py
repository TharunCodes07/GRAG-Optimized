"""Read only DEV replay. Offline union for diagnosis only. Run with -B from laya-final."""
from pathlib import Path
import sys,json,re,pickle,statistics,collections
sys.path[:0]=['scripts','.']
from benchmark_capsule_paths import DATA,BUILD,object_sha,sha
from capsule_pool_width_experiment import split_rows
from capsule_3hop_campaign import load_common,load_preds,run_reader,expand_hop,build_adj
from capsule_generation_ablation import score
from src.adapters.datasets.metaqa import _entity_id
p=Path('artifacts/cache/capsule_paths/astra_paths_v2')
out=Path(__file__).parent
rows=split_rows(DATA,'dev')
plans,tops=load_preds('dev')
dev=json.load(open(p/'dev_results.json'))
assert dev['protocol']==json.load(open(p/'dev_protocol.json')) and dev['protocol']['sample_sha256']==object_sha(rows)
assert dev['rows']==sum([json.load(open(p/f'dev_pass{i}.json')) for i in range(3)],[])
lock=json.load(open(p/'selection_lock.json'))
assert lock['fingerprints']==json.load(open(p/'fingerprints.json')) and sha(p/'dev_results.json')==lock['dev_results_sha256']
assert all(sha(f)==s for f,s in lock['fingerprints']['code'].items()) and sha(BUILD)==lock['fingerprints']['inputs']['build']
records={(d['id'],d['approach']):d for d in dev['rows'] if d['pass_index']==0}
assert len(records)==900
for d in dev['rows']:
 assert all(d[k]==records[d['id'],d['approach']][k] for k in ['evidence_sha256','prediction_sha256','f1','em','recall','widths','extra_capsules'])
saved={}
with open(p/'evidence_audit.jsonl') as f:
 for i in range(900):
  e=json.loads(next(f)); key=e['id'],e['mode']
  assert ':dev:' in e['id'] and key not in saved and object_sha(e['facts'])==records[key]['evidence_sha256']
  saved[key]=e
print('Verified DEV inputs, three passes, 900 distinct evidence proofs',flush=True)
g,costs,hdr=load_common(DATA)
edge=list(g.edges)
build=pickle.load(open(BUILD,'rb'))
caps={c.id:c.edge_ids for c in build.capsules}
represented=set().union(*caps.values())
rep=build_adj(g,sorted(represented))
kb=build_adj(g,sorted(g.edges))
def walk(adj,plan,seed):
 front={seed:[()]}; sets=[{seed}]; visited=0
 for rd in plan or []:
  front,visited,trip=expand_hop(front,[tuple(rd)],rd[1],*adj,visited,40000)
  assert not trip
  sets.append(set(front))
 return sets, set(front)-{seed}
def integral(q,plan):
 return [tuple(r) for r in plan] if plan else None
summary=[]; keys=collections.defaultdict(set)
for q in rows:
 i=q['id'];d=records[i,'B'];e=saved[i,'B']; seed=_entity_id(re.search(r'\[([^]]+)\]',q['question']).group(1))
 plan=integral(q,plans[i]['plan']); gold={_entity_id(a) for a in q['answers']}
 allowed={edge[x] for x,y in e['facts']}
 pred=run_reader('lexbeam',g,seed,plan,allowed,q['question'],None)[0]
 assert object_sha(sorted(pred))==d['prediction_sha256']
 assert set(e['admitted'])<=set(caps)
 assert plans[i]['plan']==tops[i]['plans'][0]
 other=integral(q,tops[i]['plans'][1])
 typ='null' if not plan else 'match' if q['scoring_only_plan']==plan else 'wrong'
 info={k:d[k] for k in ('id','f1','hop','recall','em','extra_saturated','extra_capsules','fallback','widths','context_tokens','inspected_pairs','seed_memberships','posting_requests_step2','posting_requests_step3','opened_memberships')}
 info.update(typ=typ,missing=len(gold-pred),spurious=len(pred-gold),gold=len(gold),plan=plan,other=other,other_match=q['scoring_only_plan']==other)
 if plan:
  admitted=set().union(*(caps[c] for c in e['admitted']))
  a,ap=walk(build_adj(g,sorted(admitted)),plan,seed)
  b,bp=walk(rep,plan,seed); c,cp=walk(kb,plan,seed)
  info.update(adm=score(ap,gold)['f1'],rep=score(bp,gold)['f1'],kb=score(cp,gold)['f1'],rep_widths=list(map(len,b)),kb_widths=list(map(len,c)),adm_widths=list(map(len,a)),delta_add=len((bp-ap)&gold),delta_del=len((bp-ap)-gold),delta_kb=len((cp-bp)&gold),rep_fn=len(gold-bp),rep_fp=len(bp-gold),kb_fn=len(gold-cp),kb_fp=len(cp-gold),step=next((j for j in range(1,len(a)) if b[j]-a[j]),0),lost=[],kb_extra=[])
  if typ=='match' and len(plan)>=2:
   for j,rd in enumerate(plan):
    for n in sorted(b[j]):
     es={z[3] for z in rep[rd[1]=='in'].get(n,[]) if z[:2]==rd}
     k=(n,*rd);keys[k]=es
     if n in a[j] and es-admitted:
      info['lost'].append((j+1,k,len(es),len(es-admitted)))
     if n in a[j] and any(z[:2]==rd and z[3] not in represented for z in kb[rd[1]=='in'].get(n,[])):
      info['kb_extra'].append(j+1)
 summary.append(info)
print('dev replay done',len(keys),flush=True)
# Only aggregate redundancy in already represented capsule memberships at predicted DEV keys.
bykey=collections.defaultdict(dict)
for cid,ids in caps.items():
 for eid in ids:
  e=g.edges[eid]
  for key in [(e.source_id,e.type,'out'),(e.target_id,e.type,'in')]:
   if key in keys:bykey[key].setdefault(cid,set()).add(eid)
for x in summary:
 for j,k,size,lost in x.get('lost',[]):
  posts=sorted(bykey[k].items(),key=lambda z:(-len(z[1]),z[0]))
  l=[v for c,v in posts]; r=4 if j==2 else 1; seen=set().union(*l[:r])
  x.setdefault('redundancy',[]).append(dict(step=j,size=size,lost=lost,postings=len(l),top_r_union=len(seen),top_r_sizes=list(map(len,l[:r])),top_r_distinct=len(set(map(frozenset,l[:r]))),unseen_at_rank=max((len(v-seen) for v in l[r:]),default=0),distinct_buckets=len(set(map(frozenset,l)))))
(out/'dev_replay.json').write_text(json.dumps(summary,indent=1))
print('done',flush=True)
