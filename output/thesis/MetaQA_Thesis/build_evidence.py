"""Export only verified MetaQA evidence for the thesis. No model jobs are run."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import statistics

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--project-root', type=Path, default=HERE.parents[2])
args = parser.parse_args()
ROOT = args.project_root.resolve()
saved = json.loads((ROOT / 'docs/final_project/figures/evidence_data.json').read_text())
selected = {k: v for k, v in saved.items() if any(k.startswith(s) for s in
    ('native_final/test/betweenness_coverage/', 'comparison/metaqa_',
     'cardinality_final/metaqa_', 'ablation_final/dev/'))}
manifest = {}
checks = []
compact = []
paired = {}
for key, values in selected.items():
    relative, system = key.split(':', 1)
    folder = ROOT / 'reports/corrected_v6' / relative
    path = folder / 'query_metrics.csv'
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = [r for r in csv.DictReader(stream) if r['system'] == system]
    assert len(rows) == values['queries'], (key, 'sample count')
    for name in ['answer_set_exact_match', 'answer_set_f1', 'latency_seconds']:
        if name in values:
            actual = statistics.mean(float(r[name]) for r in rows)
            assert math.isclose(actual, values[name], abs_tol=1e-10), (key, name)
    times = sorted(float(r['latency_seconds']) for r in rows)
    actual_p95 = times[round((len(times)-1)*0.95)]
    assert math.isclose(actual_p95, values['latency_p95_seconds'], abs_tol=1e-10), (key, 'p95')
    checks.append({'run': key, 'questions': len(rows), 'means_and_p95_match': True})
    for r in rows:
        compact.append({k: r.get(k, '') for k in [
            'system', 'sample_id', 'question', 'answers', 'generated_answer',
            'answer_set_exact_match', 'answer_set_precision', 'answer_set_recall',
            'answer_set_f1', 'latency_seconds'] } | {'run': key})
    for source in [path, folder/'summary_metrics.json', folder/'run_config.json']:
        manifest[str(source.relative_to(ROOT)).replace('\\', '/')] = hashlib.sha256(source.read_bytes()).hexdigest()
    if relative.startswith('cardinality_final'):
        paired[relative] = [r['sample_id'] for r in rows]
assert paired['cardinality_final/metaqa_normal'] == paired['cardinality_final/metaqa_optimized']
for hop in [2, 3]:
    ids = [[r['sample_id'] for r in compact if r['run'] == f'comparison/metaqa_{hop}hop_vanilla_test:{sys}']
           for sys in ['normal_grag', 'optimized_grag']]
    assert ids[0] == ids[1]
    checks.append({'comparison_hop': hop, 'paired_ids_match': True})
meta_path = ROOT / 'artifacts/rgcn/metaqa_corrected_v6/capsule_rgcn_metadata.json'
meta = json.loads(meta_path.read_text())
manifest[str(meta_path.relative_to(ROOT)).replace('\\', '/')] = hashlib.sha256(meta_path.read_bytes()).hexdigest()
planner_path = ROOT / 'artifacts/models/relation_plan_v6.json'
planner = json.loads(planner_path.read_text())
manifest[str(planner_path.relative_to(ROOT)).replace('\\', '/')] = hashlib.sha256(planner_path.read_bytes()).hexdigest()
selected['metaqa_structural_training'] = {k: meta[k] for k in [
    'history', 'validation_metrics', 'unique_train_triples', 'unique_validation_triples',
    'duplicate_split_overlap', 'ranking_protocol', 'decoder', 'runtime_role']}
selected['metaqa_relation_planner'] = {k: planner[k] for k in [
    'model', 'seed', 'training_questions', 'dev_questions', 'dev_accuracy',
    'dev_accuracy_by_hop', 'runtime_inputs', 'sampling']}
selected['metaqa_relation_planner']['class_count'] = len(planner['classes'])
selected['native_error_counts'] = {}
for hop in [1, 2, 3]:
    errors = [r for r in compact if r['run'] == f'native_final/test/betweenness_coverage/planned/{hop}hop:planned'
              and float(r['answer_set_exact_match']) == 0]
    selected['native_error_counts'][str(hop)] = {
        'extra_only': sum(float(r['answer_set_precision']) < 1 and float(r['answer_set_recall']) == 1 for r in errors),
        'missing_only': sum(float(r['answer_set_precision']) == 1 and float(r['answer_set_recall']) < 1 for r in errors),
        'both': sum(float(r['answer_set_precision']) < 1 and float(r['answer_set_recall']) < 1 for r in errors)}
(HERE/'evidence/metaqa_evidence.json').write_text(json.dumps(selected, indent=2), encoding='utf-8')
(HERE/'evidence/source_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
(HERE/'evidence/verification.json').write_text(json.dumps({'checks': checks, 'generation_ids_match': True}, indent=2), encoding='utf-8')
with (HERE/'evidence/per_question_metrics.csv').open('w', encoding='utf-8', newline='') as stream:
    writer = csv.DictWriter(stream, fieldnames=list(compact[0]))
    writer.writeheader(); writer.writerows(compact)

def metric(prefix, system, name):
    return selected[f'{prefix}:{system}'][name]

def tablefile(name, header, rows):
    (HERE/'data'/name).write_text(' '.join(header)+'\n'+'\n'.join(' '.join(map(str,r)) for r in rows)+'\n')

native = []
for hop in [1,2,3]:
    p = f'native_final/test/betweenness_coverage/planned/{hop}hop'
    c = f'native_final/test/betweenness_coverage/capsule_only/{hop}hop'
    native.append([hop, 100*metric(p,'planned','answer_set_exact_match'),
        100*metric(c,'capsule_only','answer_set_exact_match'),
        100*metric(p,'planned','answer_set_f1'), 100*metric(c,'capsule_only','answer_set_f1')])
tablefile('native.dat', ['hop','planned_em','capsule_em','planned_f1','capsule_f1'],native)
latency=[]
for hop in [2,3]:
    p=f'comparison/metaqa_{hop}hop_vanilla_test'
    latency.append([hop]+[1000*metric(p,s,n) for s in ['normal_grag','optimized_grag']
        for n in ['latency_seconds','latency_p95_seconds']])
tablefile('latency.dat',['hop','baseline_mean','baseline_p95','optimized_mean','optimized_p95'],latency)
ablation=[]
for hop in [1,2,3]:
    ablation.append([hop]+[100*metric(f'ablation_final/dev/{strategy}/capsule_only/{hop}hop','capsule_only','answer_set_exact_match')
        for strategy in ['degree','betweenness_coverage']])
tablefile('anchors.dat',['hop','degree_em','betweenness_em'],ablation)
tablefile('training.dat',['epoch','train','validation'],[[r['epoch'],r['train_loss'],r['val_loss']] for r in meta['history']])
tablefile('generation.dat',['system','em','f1'],[[i,100*metric(f'cardinality_final/metaqa_{s}','qwen_saved_context','answer_set_exact_match'),
    100*metric(f'cardinality_final/metaqa_{s}','qwen_saved_context','answer_set_f1')] for i,s in enumerate(['normal','optimized'],1)])
print(f'Verified {len(checks)} checks; exported {len(compact)} MetaQA records and five plot tables.')
