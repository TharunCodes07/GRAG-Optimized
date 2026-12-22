"""Parent review of locked artifacts, paired results and cohort identities."""
import hashlib
import json
from pathlib import Path
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
RUN = ROOT/'artifacts/cache/capsule_paths/round2_v1'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load(name):
    return json.loads((RUN/name).read_text(encoding='utf8'))


def canonical(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def main():
    manifest = load('complete_manifest.json')
    for relative, expected in manifest['files'].items():
        path = (RUN/relative).resolve()
        assert path.is_relative_to(RUN.resolve()) and sha(path) == expected, relative
    lock = load('selection_lock.json')
    payload = dict(lock)
    stored = payload.pop('lock_sha256')
    assert canonical(payload) == stored
    assert lock['selection']['winner'] == 'H'
    for relative, expected in lock['fingerprints']['code'].items():
        assert sha(ROOT/relative) == expected
    old = json.loads((ROOT/'artifacts/cache/capsule_paths/astra_paths_v2/results.json').read_text())
    regression = load('regression_all.json')
    incumbent = {r['id']:r for r in regression['rows'] if r['approach']=='B'}
    old_rows = {r['id']:r for r in old['rows']}
    assert len(regression['rows']) == 600 and len(incumbent) == len(old_rows) ==300
    for qid, row in incumbent.items():
        assert all(row[k] == old_rows[qid][k] for k in ('f1','em','evidence_sha256','prediction_sha256'))
    cohort, excluded = load('cohort_manifest.json'), load('cohort_exclusions.json')
    normalize = lambda q: ' '.join(unicodedata.normalize('NFKC',q).casefold().split())
    excluded_ids, excluded_text = set(excluded['ids']), set(excluded['questions'])
    assert len(cohort['rows'])==500
    assert all(r['id'] not in excluded_ids and normalize(r['question']) not in excluded_text for r in cohort['rows'])
    from src.adapters.datasets.metaqa import _find_metaqa_file
    data = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')
    checked = 0
    for hop in (1,2,3):
        for split in ('train','dev'):
            path = _find_metaqa_file(data,f'{hop}-hop','vanilla',f'qa_{split}.txt')
            with path.open(encoding='utf8') as handle:
                for raw in handle:
                    question = raw.partition('\t')[0].rstrip('\r\n')
                    if question:
                        assert normalize(question) in excluded_text
                        checked +=1
    unique = {}
    path = _find_metaqa_file(data,'3-hop','vanilla','qa_test.txt')
    assert sha(path)==cohort['source_sha256']
    with path.open(encoding='utf8') as handle:
        for i, raw in enumerate(handle):
            q = raw.partition('\t')[0].rstrip('\r\n')
            qid = f'metaqa:3-hop:vanilla:test:{i}'
            normalized=normalize(q)
            if q and qid not in excluded_ids and normalized not in excluded_text and normalized not in unique:
                unique[normalized]=dict(id=qid,question=q,physical_line=i,hop=3)
    ordered=sorted(unique.values(),key=lambda r:(hashlib.sha256(('astra-round2-3hop-20261217-v1|'+r['id']).encode()).digest(),r['id']))
    assert len(ordered)==cohort['eligible_count'] and ordered[:500]==cohort['rows']
    ready, outputs=load('cohort_ready.json'),load('confirmation_evidence_lock.json')
    assert sha(RUN/'cohort_manifest.json')==ready['cohort_sha256']
    assert sha(RUN/'cohort_predictions.json')==ready['predictions_sha256']
    assert sha(RUN/'confirmation_unscored.json')==outputs['outputs_sha256']
    assert sha(RUN/'confirmation_proofs.jsonl')==outputs['proofs_sha256']
    assert all(not any(k in r for k in ('f1','em','answers')) for r in load('confirmation_unscored.json')['rows'])
    assert (RUN/'cohort_predictions.json').stat().st_mtime <= (RUN/'regression_started.json').stat().st_mtime
    assert (RUN/'selection_lock.json').stat().st_mtime <= (RUN/'cohort_started.json').stat().st_mtime
    assert (RUN/'confirmation_evidence_lock.json').stat().st_mtime <= (RUN/'confirmation_results.json').stat().st_mtime
    result=load('confirmation_results.json')
    groups={m:[r for r in result['rows'] if r['approach']==m] for m in ('B','H')}
    assert all(len(g)==len({r['id'] for r in g})==500 for g in groups.values())
    predictions=load('cohort_predictions.json')['rows']
    assert set(predictions)=={r['id'] for r in cohort['rows']}
    for group in groups.values():
        assert {r['id'] for r in group}==set(predictions)
        assert all(r['context_tokens']<=32000 and not r['overflow'] and not r['budget_violations'] and not r['provenance_violations'] for r in group)
    estimate=sum(r['f1'] for r in groups['H'])/500
    assert abs(estimate-result['confirmation']['f1'])<1e-12
    assert result['confirmation']['f1_ci95'][0] >=.75
    review=dict(passed=True,manifest_files=len(manifest['files']),lock_sha256=stored,
        prior_B_300_predictions_and_proofs_match=True,cohort_n=500,eligible=len(ordered),
        train_dev_exclusion_rows_verified=checked,nulls=sum(r['plan'] is None for r in predictions.values()),
        H_f1=estimate,H_f1_ci95=result['confirmation']['f1_ci95'],all_failures_retained=True,
        cohort_label=cohort['label'],evidence_hashed_before_scoring=True)
    target=ROOT/'docs/capsule_size_ablation/round2_parent_review.json'
    target.write_text(json.dumps(review,indent=2),encoding='utf8')
    print(json.dumps(review))


if __name__=='__main__':
    main()
