"""Regenerate manuscript tables from frozen, local experiment records."""
import hashlib
import json
from pathlib import Path
import numpy as np

PAPER=Path(__file__).resolve().parents[1]
ROOT=next((p for p in PAPER.parents if (p/'.worktrees/laya-final/artifacts/cache').is_dir()),None)
if ROOT is None:
    raise SystemExit('Table regeneration requires the original repository experiment caches; compilation uses the included tables.')
WORK=ROOT/'.worktrees/laya-final'
CACHE=WORK/'artifacts/cache'
ROUND1=CACHE/'capsule_paths/astra_paths_v2'
ROUND2=CACHE/'capsule_paths/round2_v1'

def read(path):return json.loads(path.read_text(encoding='utf8'))
def write(name,text):
    p=PAPER/'tables'/name;p.parent.mkdir(exist_ok=True);p.write_text(text,encoding='utf8')
def grouped(dataset,method):return {r['hop']:r for r in dataset['summary'] if r['approach']==method}
def line(values):return ' & '.join(map(str,values))+r' \\'+'\n'

ms=read(CACHE/'hop_depth_final/results.json')
c=read(ROUND1/'paired_control.json');b=read(ROUND2/'paired_incumbent.json');h=read(ROUND2/'results.json')
datasets=[('MS--BFS$_1$',ms,'ms_bfs_h1'),('MS--BFS$_2$',ms,'ms_bfs_h2'),('MS--BFS$_3$',ms,'ms_bfs_h3'),
          ('Whole-capsule $C$',c,'capsule_current'),('Path + frontier $B$',b,'capsule_incumbent'),
          (r'\textbf{CapsulePath $H$}',h,'capsule_improved')]
rows=''
for label,dataset,key in datasets:
    s=grouped(dataset,key);r=s[0]
    rows+=line([label,*[f'{s[k]["f1"]*100:.2f}' for k in (1,2,3)],f'{r["f1"]*100:.2f}',f'{r["em"]*100:.2f}',f'{r["total_ms_p50"]:.2f}',f'{r["total_ms_p95"]:.2f}'])
write('matched_rows.tex',rows)
rows=''
for stage,path,methods in [('I',ROUND1/'dev_results.json',['C','P','B']),('II',ROUND2/'dev_results.json',['B','D','H'])]:
    d=read(path)
    for method in methods:
        s=grouped(d,method);r=s[0]
        rows+=line([stage,method,f'{s[1]["f1"]*100:.2f}',f'{s[2]["f1"]*100:.2f}',f'{s[3]["f1"]*100:.2f}',f'{r["f1"]*100:.2f}',f'{r["em"]*100:.2f}',f'{r["total_ms_p50"]:.2f}',f'{r["total_ms_p95"]:.2f}'])
write('ablation_rows.tex',rows)
confirmation=read(ROUND2/'confirmation_results.json')
samples={m:sorted([r for r in confirmation['rows'] if r['approach']==m],key=lambda r:r['id']) for m in ('B','H')}
rng=np.random.default_rng(6122618);ind=rng.integers(0,500,(10000,500))
ci_b=np.percentile(np.array([r['f1'] for r in samples['B']])[ind].mean(axis=1),[2.5,97.5])
rows=''
for m in ('B','H'):
    s=grouped(confirmation,m)[3];ci=ci_b if m=='B' else confirmation['confirmation']['f1_ci95']
    rows+=line([m,f'{s["f1"]*100:.2f}',f'[{ci[0]*100:.2f}, {ci[1]*100:.2f}]',f'{s["em"]*100:.2f}',f'{s["total_ms_p50"]:.2f}',f'{s["total_ms_p95"]:.2f}'])
write('confirmation_rows.tex',rows)
rows=''
for m in ('B','D','H'):
    prep=read(ROUND2/f'deploy_{m}.json')
    rows+=line([m,f'{prep["seconds"]:.2f}',f'{prep["after_aux"]["peak_rss"]/2**20:.1f}',f'{prep["incremental_rss_bytes"]/2**20:.1f}'])
write('preparation_rows.tex',rows)
rows=''
for label,key in [('MS--BFS$_1$','ms_bfs_h1'),('MS--BFS$_2$','ms_bfs_h2'),('MS--BFS$_3$','ms_bfs_h3')]:
    s=grouped(ms,key)[0]
    rows+=line([label,f'{s["candidate_facts_mean"]:,.0f}',f'{s["selected_facts"]:,.0f}',f'{s["context_tokens"]:,.0f}'])
for label,dataset,key in [('$B$',b,'capsule_incumbent'),('$H$',h,'capsule_improved')]:
    s=grouped(dataset,key)[0]
    rows+=line([label,f'{s["candidate_facts_mean"]:,.0f}',f'{s["selected_facts"]:,.0f}',f'{s["context_tokens"]:,.0f}'])
write('evidence_rows.tex',rows)
sources=[CACHE/'hop_depth_final/results.json',ROUND1/'dev_results.json',ROUND1/'paired_control.json',ROUND2/'dev_results.json',ROUND2/'results.json',ROUND2/'paired_incumbent.json',ROUND2/'confirmation_results.json',ROUND2/'final_verification.json',ROUND2/'independent_cohort_audit.json',ROUND2/'selection_lock.json']
ledger={'sources':{str(p.relative_to(WORK)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},'confirmation_B_ci95':ci_b.tolist(),'confirmation_H':confirmation['confirmation'],'matched_H_f1':grouped(h,'capsule_improved')[0]['f1'],'matched_H_3hop_f1':grouped(h,'capsule_improved')[3]['f1'],'matched_speed_ratio':grouped(ms,'ms_bfs_h3')[0]['total_ms_p50']/grouped(h,'capsule_improved')[0]['total_ms_p50'],'proof_audit':read(ROUND2/'final_verification.json'),'cohort_audit':read(ROUND2/'independent_cohort_audit.json')}
metric_fields=('hop','n','f1','em','total_ms_p50','total_ms_p95','candidate_facts_mean','selected_facts','context_tokens')
def compact(dataset,method):
    return [{k:r[k] for k in metric_fields if k in r} for r in dataset['summary'] if r['approach']==method]
ledger['table_metrics']={
    'matched':{key:compact(dataset,key) for _,dataset,key in datasets},
    'development_I':{m:compact(read(ROUND1/'dev_results.json'),m) for m in ('C','P','B')},
    'development_II':{m:compact(read(ROUND2/'dev_results.json'),m) for m in ('B','D','H')},
    'confirmation':{m:compact(confirmation,m) for m in ('B','H')},
    'preparation':{m:{'seconds':(p:=read(ROUND2/f'deploy_{m}.json'))['seconds'],
                      'peak_rss_bytes':p['after_aux']['peak_rss'],
                      'auxiliary_delta_bytes':p['incremental_rss_bytes']} for m in ('B','D','H')},
}
ledger['selection_fingerprints']=read(ROUND2/'selection_lock.json')['fingerprints']
ledger['run_manifest']=read(ROUND2/'complete_manifest.json')
(PAPER/'evidence/result_ledger.json').write_text(json.dumps(ledger,indent=2),encoding='utf8')
print(json.dumps({'generated_tables':5,'B_confirmation_ci95':ci_b.tolist()}))
