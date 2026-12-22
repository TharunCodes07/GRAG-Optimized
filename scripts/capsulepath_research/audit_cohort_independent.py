import hashlib,json,re,sys,unicodedata
from pathlib import Path
root=Path.cwd();sys.path[:0]=[str(root),str(root/'scripts')]
from src.adapters.datasets.metaqa import _find_metaqa_file
from benchmark_capsule_paths import DATA,object_sha,sha
out=root/'artifacts/cache/capsule_paths/round2_v1'
cohort=json.loads((out/'cohort_manifest.json').read_text());history=json.loads((out/'history_manifest.json').read_text());excluded=json.loads((out/'cohort_exclusions.json').read_text());ready=json.loads((out/'cohort_ready.json').read_text())
norm=lambda s:' '.join(unicodedata.normalize('NFKC',s).casefold().split())
ids=set(excluded['ids']);texts=set(excluded['questions'])
assert set(history['ids'])<=ids and set(history['normalized_questions'])<=texts
train_dev=0
for hop in (1,2,3):
 for split in ('train','dev'):
  path=_find_metaqa_file(DATA,f'{hop}-hop','vanilla',f'qa_{split}.txt')
  assert sha(path)==history['train_dev_sources'][str(path)]
  with path.open(encoding='utf8') as f:
   for raw in f:
    q=raw.partition('\t')[0].rstrip('\r\n')
    if q: assert norm(q) in texts;train_dev+=1
path=_find_metaqa_file(DATA,'3-hop','vanilla','qa_test.txt');unique={}
with path.open(encoding='utf8') as f:
 for line,raw in enumerate(f):
  q=raw.partition('\t')[0].rstrip('\r\n');qid=f'metaqa:3-hop:vanilla:test:{line}';n=norm(q)
  if not q or qid in ids or n in texts or n in unique:continue
  unique[n]=dict(id=qid,question=q,physical_line=line,hop=3)
ordered=sorted(unique.values(),key=lambda r:(hashlib.sha256(('astra-round2-3hop-20261217-v1|'+r['id']).encode()).digest(),r['id']))
assert len(ordered)==cohort['eligible_count']==12982 and ordered[:500]==cohort['rows']
assert sha(path)==cohort['source_sha256']
assert object_sha([r['id'] for r in cohort['rows']])==cohort['ids_sha256']
assert object_sha(cohort['rows'])==cohort['identities_sha256']
assert object_sha([sorted(ids),sorted(texts)])==cohort['exclusions_sha256']
assert ready['cohort_sha256']==sha(out/'cohort_manifest.json') and ready['predictions_sha256']==sha(out/'cohort_predictions.json')
preds=json.loads((out/'cohort_predictions.json').read_text());assert set(preds['rows'])=={r['id'] for r in cohort['rows']}
assert not any(re.search(r'api[_-]?key|secret|credential|password|access[_-]?token',Path(s['path']).name,re.I) for s in history['sources'])
result=dict(passed=True,n=500,eligible=len(ordered),train_dev_text_rows_checked=train_dev,history_sources=len(history['sources']),history_errors=history['errors'],history_unresolved=history['unresolved'],exclusions_ids=len(ids),excluded_texts=len(texts),ordered_id_hash=cohort['ids_sha256'],predictions_sha256=ready['predictions_sha256'],null_predictions=sum(v['plan'] is None for v in preds['rows'].values()),identity_only=True,label=cohort['label'])
(out/'independent_cohort_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
