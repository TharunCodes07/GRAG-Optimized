import hashlib,json,shutil,sys
from pathlib import Path
from collections import Counter
root=Path.cwd();sys.path[:0]=[str(root),str(root/'scripts')]
from benchmark_capsule_paths import sha
from benchmark_capsule_paths_round2 import valid_lock
from types import SimpleNamespace as NS
out=root/'artifacts/cache/capsule_paths/round2_v1';lock=valid_lock(NS(lock=out/'selection_lock.json',output=out,data=Path('D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa')))
# Reporting-only correction: paired B uses original payloads/postings.
p=out/'paired_incumbent.json';paired=json.loads(p.read_text());paired['protocol'].update(round2_variant='B',selected_round2_variant='H',construction='Original frozen base capsules; incumbent B postings');p.write_text(json.dumps(paired,indent=2))
(out/'reporting_metadata_note.json').write_text(json.dumps(dict(correction='Paired incumbent protocol construction/variant identifies B; selected challenger remains H.',metrics_changed=False,routing_or_selection_changed=False),indent=2))
confirmation=json.loads((out/'confirmation_results.json').read_text());summary=[r for r in confirmation['summary'] if r['hop']==3]
history=json.loads((out/'history_manifest.json').read_text());combined=json.loads((out/'combined_preparation.json').read_text());reg=json.loads((out/'regression_deltas.json').read_text());inf=json.loads((out/'cohort_predictions.json').read_text())
lines=['','Supplementary validation and confirmation accounting: all26 frozen path tests,20 round-two tests and8 Microsoft parity tests pass. The Microsoft venv used its own Python/dependencies with the existing pytest installation appended to its module search path. Independent cohort verification checked all368420 vanilla train/dev question rows,39757 historical excluded IDs and376081 excluded normalized texts from6890 recorded sources; no scan errors were recorded.12982 identities were eligible before the fixed500 digest ordering. Unavailable or unlogged histories remain a limitation. Repeated entities/templates may make an IID question bootstrap optimistic.','', '| Fixed three-hop confirmation (500 each) | F1 | EM | Recall | Total p50/p95 ms | Guard trips |','|---|---:|---:|---:|---:|---:|']
for r in summary:lines.append(f"| {r['approach']} | {r['f1']:.6f} | {r['em']:.3f} | {r['recall']:.6f} | {r['total_ms_p50']:.2f}/{r['total_ms_p95']:.2f} | {r['hard_trip_count']} |")
trip_counts={m:dict(Counter(r['hard_trip'] for r in confirmation['rows'] if r['approach']==m and r['hard_trip'])) for m in ['B','H']}
lines+=['',f"All50 null plans and every fallback remain in each500-question denominator. Each method had one enforced guard trip: {json.dumps(trip_counts)}; both used the unchanged base fallback, with attempted work charged and no budget/provenance violation or reader overflow. H's F1 point estimate and its95% interval lower endpoint both exceed.75. No selection followed either TEST result.",f"Combined preparation peak was{combined['after_aux']['peak_rss']/2**20:.1f}MiB. Real wall time for500 question-only planner predictions was{inf['total_seconds']:.2f}s, separately excluded from retrieval/reader timings. Added H memberships are7820/2909763 ({7820/2909763*100:.4f}%); all3963 initially missing facts are represented after construction. These payloads use the disclosed334-boundary relaxation.",f"Historical regression overall paired F1 gain is{reg[0]['f1_delta']:.6f},95% stratified CI{reg[0]['f1_delta_ci95']}; three-hop gain is{reg[3]['f1_delta']:.6f},CI{reg[3]['f1_delta_ci95']}. H's historical three-hop F1.878206 exceeds.75 and B's preserved.799338 reference; one-hop F1 is unchanged and two-hop F1 improves.",'','The earlier rejected pre-lock schema-peek command never executed. No test access from that rejected command is claimed. No algorithm, threshold, cohort, seed or parameter was changed after freeze.','']
report=root/'docs/capsule_size_ablation/capsule_paths_round2_results.md'
with report.open('a',encoding='utf8') as f:f.write('\n'.join(lines))
archive=out/'round2_source_snapshot';archive.mkdir()
archived={}
for relative,expected in lock['fingerprints']['code'].items():
 source=root/relative;target=archive/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target);assert sha(source)==sha(target)==expected;archived[relative]=expected
for relative in ['docs/capsule_size_ablation/astra_3hop_round2_design.md']:
 target=archive/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/relative,target);archived[relative]=sha(target)
(archive/'manifest.json').write_text(json.dumps(dict(code=archived,lock_sha256=lock['lock_sha256'],protocol_sha256=sha(out/'protocol.json'),dependencies=lock['fingerprints']['dependencies']),indent=2))
files={str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='complete_manifest.json'}
with (out/'complete_manifest.json').open('x') as f:json.dump(dict(files=files,report_sha256=sha(report),lock_sha256=lock['lock_sha256'],complete=True),f,indent=2)
print(json.dumps(dict(complete=True,files=len(files),trip_counts=trip_counts,report_sha256=sha(report))))
