import sys,json,pickle,collections,statistics,re
sys.path[:0]=['scripts','.']
from capsule_pool_width_experiment import split_rows
from benchmark_capsule_paths import DATA,BUILD
from capsule_3hop_campaign import load_common,load_preds,expand_hop,build_adj
from src.adapters.datasets.metaqa import _entity_id
g,costs,h=load_common(DATA)
r=pickle.load(open(BUILD,'rb'))
nc=collections.defaultdict(set)
for c in r.capsules:
 for n in c.node_ids:nc[n].add(c.id)
byid={c.id:c for c in r.capsules}
rep=set().union(*(c.edge_ids for c in r.capsules))
lost=[e for e in g.edges.values() if e.id not in rep]
deg=collections.Counter(n for e in lost for n in [e.source_id,e.target_id])
print('missing',len(lost),collections.Counter(e.type for e in lost),len(deg),max(deg.values()),'co-located',sum(bool(nc[e.source_id]&nc[e.target_id]) for e in lost))
print('both missing',collections.Counter((bool(nc[e.source_id]),bool(nc[e.target_id])) for e in lost))
print('spare',collections.Counter((len(c.node_ids)<900,len(c.boundary_node_ids)<270,len(c.edge_ids)<3200) for c in r.capsules))
print('eligible either',sum(any(len(byid[c].node_ids)<900 and len(byid[c].boundary_node_ids)<270 and len(byid[c].edge_ids)<3200 for c in nc[e.source_id]|nc[e.target_id]) for e in lost))
def groups(es):
 adj=collections.defaultdict(set)
 for e in es:adj[e.source_id].add(e.target_id);adj[e.target_id].add(e.source_id)
 done=set(); sizes=[]
 for n in adj:
  if n in done:continue
  todo=[n];done.add(n);v=m=0
  while todo:
   z=todo.pop(); v+=1;m+=len(adj[z])
   for y in adj[z]-done:done.add(y);todo.append(y)
  sizes.append((v,m//2))
 return len(sizes),sorted(sizes,reverse=True)[:12],sum(a==2 for a,b in sizes)
print('components',groups(lost))
rows=split_rows(DATA,'dev');plans,_=load_preds('dev')
a=build_adj(g,sorted(rep)); b=build_adj(g,sorted(g.edges))
for hop in (2,3):
 keycounts=collections.Counter();loss=collections.Counter()
 for q in rows:
  plan=plans[q['id']]['plan']
  if q['hop']!=hop or not plan or q['scoring_only_plan']!=list(map(tuple,plan)):continue
  seed=_entity_id(re.search(r'\[([^]]+)\]',q['question']).group(1))
  f={seed:[()]}; t={seed:[()]}; first=False
  for j,rd in enumerate(plan):
   for n in f:
    miss=[eid for rel,d,target,eid in b[rd[1]=='in'].get(n,()) if [rel,d]==rd and eid not in rep]
    if miss:keycounts[(j+1,rd[1])]+=len(miss)
   f=expand_hop(f,[tuple(rd)],rd[1],*a,0,40000)[0]
   t=expand_hop(t,[tuple(rd)],rd[1],*b,0,40000)[0]
   if not first and set(t)-set(f):first=True;loss[j+1]+=1
 print(hop,keycounts,loss)
p='artifacts/cache/capsule_paths/astra_paths_v2/'
audit={}
with open(p+'evidence_audit.jsonl') as f:
 for j in range(900):
  e=json.loads(next(f));assert ':dev:' in e['id']
  if e['mode']=='B':audit[e['id']]=e
plans,_=load_preds('dev')
rr={x['id']:x for x in json.load(open('artifacts/cache/capsule_paths/round2_design/dev_replay.json'))}
deficit=[]
for q in split_rows(DATA,'dev'):
 v=rr[q['id']];plan=plans[q['id']]['plan']
 if v['typ']!='match' or q['hop']!=3:continue
 seed=_entity_id(re.search(r'\[([^]]+)\]',q['question']).group(1)); init=audit[q['id']]['admitted'][:32]
 if not v['fallback']:
  selected=set(map(tuple,plan))
  counts=sum(int((e.type,'in') in selected)+int((e.type,'out') in selected) for cid in audit[q['id']]['admitted'] for e in byid[cid].edges)
  deficit.append(counts)
 else:
  print('dead',v['widths'],len(nc[seed]),len(set(init)&nc[seed]),len(byid[init[0]].edge_ids),len(byid[init[0]].node_ids))
print('eager rd pairs',len(deficit),statistics.median(deficit),statistics.mean(deficit),max(deficit))
print('max nonmissing orientations per capsule',max(len(c.edge_ids) for c in r.capsules))
import json,statistics as s,collections as c
rows=json.load(open('artifacts/cache/capsule_paths/round2_design/dev_replay.json'))
def stat(g):
 print(len(g),'f1/EM/rec',*[round(s.mean(x[k] for x in g),6) for k in ['f1','em','recall']], 'F1 loss',round(sum(1-x['f1'] for x in g),4), 'fn fp mixed',c.Counter((x['missing']>0,x['spurious']>0) for x in g),'altmatch',sum(x['other_match'] for x in g))
 if all('adm' in x for x in g):print('  adm rep kb',*[round(s.mean(x[k] for x in g),6) for k in ['adm','rep','kb']], 'step', c.Counter(x['step'] for x in g),'rep gain/loss',sum(x['rep']>x['f1'] for x in g),sum(x['rep']<x['f1'] for x in g),'rep/kb missed + fp',*[sum(x[k] for x in g) for k in ['rep_fn','rep_fp','kb_fn','kb_fp']])
for h in (1,2,3):
 for t in (None,'match','null','wrong'):
  print(h,t,end=' ');stat([x for x in rows if x['hop']==h and (not t or x['typ']==t)])
g=[x for x in rows if x['hop']==3 and x['typ']=='match']
for filt in [lambda x:x['fallback'],lambda x:not x['fallback'],lambda x:x['extra_saturated']]:
 stat(list(filter(filt,g)))
for j in (2,3):
 vals=[z for x in g for z in x.get('redundancy',[]) if z['step']==j]
 print(j,len(vals),sum(z['lost'] for z in vals),sum(z['top_r_distinct']==1 for z in vals),sum(z['unseen_at_rank']>0 for z in vals),sum(z['unseen_at_rank'] for z in vals),sum(sum(z['top_r_sizes']) for z in vals),sum(z['top_r_union'] for z in vals))
print('saturation',[(x['hop'],x['typ'],x['widths'],x['adm_widths'],x['rep_widths'],x['f1'],x['rep'],x['step']) for x in rows if x['extra_saturated']])
print('std',s.stdev(x['f1'] for x in rows if x['hop']==3))
print('max',*[max(x[k] for x in g if not x['fallback']) for k in ['context_tokens','inspected_pairs','extra_capsules','posting_requests_step2','posting_requests_step3','opened_memberships']])
dev={r['id']:r for r in split_rows(DATA,'dev')}
for cap in (13,24,32,48,64):
 p=json.load(open(f'artifacts/cache/capsule_pool_width/preds_dev_cap{cap}.json'))['rows']
 def right(x):return list(map(tuple,p[x['id']]['plan'] or []))==dev[x['id']]['scoring_only_plan']
 for h in (1,2,3):
  g=[x for x in rows if x['hop']==h]
  print(cap,h,sum(right(x) for x in g),sum(right(x) for x in g if x['typ']=='null'),sum(right(x) for x in g if x['typ']=='wrong'))

