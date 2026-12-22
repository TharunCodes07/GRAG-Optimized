"""Independent round-two build, proof, decision and identity-cohort verification."""
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import unicodedata

import numpy as np


def digest_object(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['approach'], 0].append(row)
        groups[row['approach'], row['hop']].append(row)
    output = []
    for (method, hop), group in sorted(groups.items()):
        rec = dict(approach=method, hop=hop, n=len({r['id'] for r in group}))
        for field in ('f1', 'em', 'strict_f1', 'recall', 'selected_facts', 'context_tokens',
                      'candidate_facts', 'expanded_entities'):
            rec[field + ('_mean' if field in ('candidate_facts', 'expanded_entities') else '')] = float(np.mean([r[field] for r in group]))
        for field in ('retrieval_ms', 'reader_ms', 'total_ms'):
            for p in (50, 95):
                rec[f'{field}_p{p}'] = float(np.median([np.percentile(
                    [r[field] for r in group if r['pass_index'] == repeat], p)
                    for repeat in sorted({r['pass_index'] for r in group})]))
        for field in ('hard_trip', 'overflow', 'budget_violations', 'provenance_violations'):
            rec[field + '_count'] = sum(bool(r[field]) for r in group)
        rec['saturation_count'] = sum(r['extra_saturated'] for r in group)
        rec['fallback_counts'] = dict(Counter(r['fallback'] for r in group if r['fallback']))
        output.append(rec)
    return output


def fixed_selection(summary, short_parity):
    by = {(r['approach'], r['hop']): r for r in summary}
    b = by['B', 0]
    acceptance = {}
    for mode in ('D', 'H'):
        r = by[mode, 0]
        checks = dict(three_hop=by[mode, 3]['f1'] + 1e-12 >= by['B', 3]['f1'] + .01,
            overall_f1=r['f1'] + 1e-12 >= b['f1'], overall_em=r['em'] + 1e-12 >= b['em'],
            one_hop=by[mode, 1]['f1'] + 1e-12 >= by['B', 1]['f1'] - .005,
            two_hop=by[mode, 2]['f1'] + 1e-12 >= by['B', 2]['f1'] - .005,
            short_plan_parity=short_parity[mode],
            p50=r['total_ms_p50'] <= 1.20 * b['total_ms_p50'] + 1e-12,
            p95=r['total_ms_p95'] <= min(1.25 * b['total_ms_p95'], 50) + 1e-12,
            zero_violations=all(r[k + '_count'] == 0 for k in (
                'hard_trip', 'overflow', 'budget_violations', 'provenance_violations')))
        acceptance[mode] = dict(passed=all(checks.values()), checks=checks)
    winner = 'B'
    if acceptance['D']['passed']:
        winner = 'H' if acceptance['H']['passed'] and by['H', 3]['f1'] + 1e-12 >= by['D', 3]['f1'] + .01 else 'D'
    elif acceptance['H']['passed']:
        winner = 'H'
    return dict(winner=winner, challenger_qualified=winner != 'B', acceptance=acceptance)


def verify_matrix(rows, ids, plans):
    expected = {(mode, qid, p) for mode in ('B', 'D', 'H') for qid in ids for p in range(3)}
    if len(ids) != 300 or len(set(ids)) != 300 or len(rows) != 2700:
        raise ValueError('Incomplete DEV matrix')
    if {(r['approach'], r['id'], r['pass_index']) for r in rows} != expected:
        raise ValueError('Duplicate or missing measured rows')
    groups = defaultdict(list)
    for row in rows:
        groups[row['approach'], row['id']].append(row)
    for key, group in groups.items():
        if len({(r['proof_sha256'], r['prediction_sha256'], r['f1'], r['em']) for r in group}) != 1:
            raise ValueError('Determinism violation')
    parity = {m: True for m in ('D', 'H')}
    for qid in ids:
        plan = plans[qid]['plan']
        if plan is None or len(plan) == 1:
            b = groups['B', qid][0]
            for m in parity:
                r = groups[m, qid][0]
                parity[m] &= (r['evidence_sha256'], r['prediction_sha256']) == (b['evidence_sha256'], b['prediction_sha256'])
    summary = summarize(rows)
    return dict(passed=True, measured_rows=2700, repeat_pairs=len(groups),
                short_parity=parity, summary=summary, selection=fixed_selection(summary, parity))


def verify_extensions(base, graph_edges, costs, manifest):
    """Independent reconstruction/capacity/provenance check, no constructor calls."""
    from src.optimized_grag.retrieval.capsule_paths_round2 import base_inventory
    payload = dict(manifest)
    version = payload.pop('manifest_version')
    assert digest_object(payload) == version
    assert base_inventory(base) == manifest['base_inventory_sha256']
    by = {c.id: c for c in base}
    represented = set().union(*(c.edge_ids for c in base))
    missing = set(graph_edges) - represented
    assert len(missing) == manifest['missing_count']
    groups=defaultdict(set);node_hosts=defaultdict(list);incidence=Counter();total=Counter()
    for eid in missing:
        e=graph_edges[eid]
        groups[e.source_id,e.type,'out'].add(eid);groups[e.target_id,e.type,'in'].add(eid)
    for cap in base:
        for node in cap.node_ids: node_hosts[node].append(cap.id)
        for e in cap.edges:
            incidence[cap.id,e.source_id,e.type,'out']+=1;incidence[cap.id,e.target_id,e.type,'in']+=1
            for node in {e.source_id,e.target_id}:total[cap.id,node]+=1
    records={tuple(p['key']):p for p in manifest['placements']+manifest['unplaced']}
    assert len(records)==len(groups)==len(manifest['placements'])+len(manifest['unplaced'])
    reconstructed=defaultdict(set);new_nodes=defaultdict(set)
    for key,eids in sorted(groups.items(),key=lambda item:(-len(item[1]),*item[0])):
        node,rel,direction=key;assert set(records[key]['edges'])==eids
        chosen=None
        for cid in sorted(node_hosts[node],key=lambda c:(-incidence[c,node,rel,direction],-total[c,node],len(by[c].edge_ids),c)):
            cap=by[cid];es=reconstructed[cid]|eids
            ns=new_nodes[cid]|{n for eid in eids for n in (graph_edges[eid].source_id,graph_edges[eid].target_id) if n not in cap.node_ids}
            if len(es)<=64 and len(ns)<=64 and len(cap.edge_ids|es)<=3200 and len(cap.node_ids|ns)<=900 and len(cap.boundary_node_ids|ns)<=334:
                chosen=cid;reconstructed[cid]=es;new_nodes[cid]=ns;break
        assert chosen==records[key]['host'],'Offline host placement mismatch'
    assert {c:dict(edges=sorted(es),nodes=sorted(new_nodes[c])) for c,es in sorted(reconstructed.items()) if es}==manifest['hosts']
    inventory=hashlib.sha256()
    for cap in sorted(base,key=lambda c:c.id):
        entry=manifest['hosts'].get(cap.id,dict(nodes=[],edges=[]))
        inventory.update(json.dumps([cap.id,sorted(cap.node_ids|set(entry['nodes'])),
            sorted(cap.edge_ids|set(entry['edges'])),sorted(cap.boundary_node_ids|set(entry['nodes']))],separators=(',',':')).encode())
        inventory.update(b'\n')
    assert inventory.hexdigest()==manifest['derived_inventory_sha256']
    memberships, orientations = Counter(), set()
    for placement in manifest['placements']:
        node, rel, direction = placement['key']
        host = by[placement['host']]
        assert node in host.node_ids
        for eid in placement['edges']:
            edge = graph_edges[eid]
            assert eid in missing and (eid, direction) not in orientations
            orientations.add((eid, direction))
            assert edge.type == rel and (edge.source_id if direction == 'out' else edge.target_id) == node
            assert eid in manifest['hosts'][host.id]['edges']
    for cid, entry in manifest['hosts'].items():
        cap = by[cid]
        edges = set(entry['edges'])
        nodes = {n for eid in edges for n in (graph_edges[eid].source_id, graph_edges[eid].target_id)} - cap.node_ids
        assert nodes == set(entry['nodes']) and edges <= missing
        assert len(edges) <= 64 and len(nodes) <= 64
        assert len(cap.edge_ids | edges) <= 3200 and len(cap.node_ids | nodes) <= 900
        assert len(cap.boundary_node_ids | nodes) <= 334
        for eid in edges:
            e = graph_edges[eid]
            assert e.source_id in cap.node_ids or e.target_id in cap.node_ids
            assert eid in costs and costs[eid] >= 0
            memberships[eid] += 1
    assert max(memberships.values(), default=0) <= 2
    assert sum(memberships.values()) == manifest['added_memberships'] <= 7926
    return dict(passed=True, missing_before=len(missing), missing_after=len(missing - memberships.keys()),
                added_memberships=sum(memberships.values()), changed_hosts=len(manifest['hosts']),
                manifest_version=version)


def normalize(question):
    return ' '.join(unicodedata.normalize('NFKC', question).casefold().split())


IDENTITY = re.compile(r'metaqa:([123])(?:-?hop)?(?::vanilla)?:((?:test|dev|train)):([0-9]+)', re.I)
QUESTION = re.compile(r'"(?:question|original_question|raw_question)"\s*:\s*("(?:[^"\\]|\\.)*")')


def official_id(hop, split, line):
    return f'metaqa:{hop}-hop:vanilla:{split}:{line}'


def identity_lines(path, hop, split):
    with Path(path).open(encoding='utf8') as handle:
        for line, raw in enumerate(handle):
            q = raw.partition('\t')[0].rstrip('\r\n')
            if q:
                yield dict(id=official_id(hop, split, line), question=q, physical_line=line, hop=hop)


def inventory_history(roots, excluded_run, official=()):
    """Stream identities/text only; never parse or report historical scores."""
    ids, questions, sources, errors, skips, unresolved = set(), set(), [], [], [], []
    by_question=defaultdict(set)
    by_entity=defaultdict(set)
    for row in official:
        q=normalize(row['question']);by_question[q].add(row['id'])
        for entity in re.findall(r'\[[^]]+\]',q): by_entity[entity].add(q)
    seen = set()
    suffixes = {'.json', '.jsonl', '.csv', '.tsv', '.txt', '.log', '.md', '.html', '.out', '.err', '.yaml', '.yml'}
    excluded_dirs = {'.git', '.venv', '.venv-laya', '.venv-msgraphrag', 'node_modules', '__pycache__',
                     '.aws', '.codex', '.agents', 'datasets', 'dataset', 'source_snapshot', 'private_base'}
    excluded_run = Path(excluded_run).resolve()
    for root in roots:
        root = Path(root)
        if not root.exists():
            errors.append(dict(path=str(root), error='unavailable historical root'))
            continue
        for directory, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in excluded_dirs and not d.startswith('.venv')
                             and not Path(directory, d).resolve().is_relative_to(excluded_run))
            for filename in sorted(files):
                path = Path(directory, filename)
                resolved = str(path.resolve()).casefold()
                # Credential names are rejected before opening OR hashing.
                if (filename.lower().startswith('.env') or re.search(
                    r'api[_-]?key|apikey|secret|credential|password|access[_-]?token',filename,re.I)):
                    skips.append(dict(path=str(path),reason='credential filename excluded before open/hash'))
                    continue
                if resolved in seen or path.suffix.lower() not in suffixes:
                    continue
                seen.add(resolved)
                parts = {p.lower() for p in path.relative_to(root).parts}
                if not parts.intersection({'artifacts', 'docs', 'reports', 'logs', 'tmp', 'cache', 'results',
                                          'output','outputs','evidence','manifests','predictions','evaluation','eval'}):
                    continue
                if filename.startswith('qa_') and path.suffix == '.txt':
                    skips.append(dict(path=str(path), reason='raw QA copy; not evidence of evaluation'))
                    continue
                found, texts, digest, carry = set(), set(), hashlib.sha256(), ''
                try:
                    with path.open('rb') as handle:
                        while True:
                            chunk = handle.read(1024 * 1024)
                            if not chunk:
                                break
                            digest.update(chunk)
                            text = carry + chunk.decode('utf8', errors='replace')
                            found.update(official_id(h, split.lower(), int(i)) for h, split, i in IDENTITY.findall(text))
                            for match in QUESTION.finditer(text):
                                try:
                                    q = json.loads(match[1])
                                    if '[' in q and ']' in q:
                                        texts.add(normalize(q))
                                except (ValueError, TypeError):
                                    pass
                            # Exact normalized official-text matching also covers bare CSV,
                            # TSV, Markdown, logs, query/state/text fields and escaped JSON.
                            # Only identity text is retained; scores are never extracted.
                            decoded=text.replace('\\u005b','[').replace('\\u005d',']')
                            normalized=normalize(decoded)
                            for entity in set(re.findall(r'\[[^]\r\n]{1,300}\]',normalized)):
                                for q in by_entity.get(entity,()):
                                    if q in normalized:
                                        texts.add(q);found.update(by_question[q])
                            # Source-line records without canonical IDs. Require an
                            # explicit raw source filename, hop, split and line field.
                            for match in re.finditer(r'qa_(test|dev|train)\.txt',text,re.I):
                                window=text[max(0,match.start()-600):match.end()+600]
                                hop_match=re.search(r'([123])-hop',window,re.I)
                                line_match=re.search(r'"(?:physical_line|source_line|line)"\s*:\s*(\d+)',window)
                                if hop_match and line_match:
                                    found.add(official_id(hop_match[1],match[1].lower(),int(line_match[1])))
                                elif line_match:
                                    unresolved.append(dict(path=str(path),reason='source-line identity missing hop',
                                                           line=int(line_match[1])))
                            carry = text[-16384:]
                    ids.update(found)
                    questions.update(texts)
                    sources.append(dict(path=str(path), sha256=digest.hexdigest(), bytes=path.stat().st_size,
                                        ids=len(found), question_texts=len(texts),
                                        identity_method='canonical/noncanonical ID regex, JSON question fields, official normalized text in all formats/fields, explicit source-line mapping; chunk streamed'))
                except OSError as error:
                    errors.append(dict(path=str(path), error=str(error)))
    # Line/text mappings for TSV/CSV and non-JSON reports are conservatively added
    # by question matching in the cohort builder; unresolved IDs remain disclosed.
    return dict(schema='astra-round2-history-v1', roots=list(map(str, roots)),
                ids=sorted(ids), normalized_questions=sorted(questions), sources=sources,
                errors=errors, skipped=skips, raw_dataset_directories_excluded=True,
                unresolved=unresolved,
                label='disjoint from documented history only',
                limitations=['Empty legacy history stub is not proof of no prior use.',
                    'Unavailable deleted/unlogged histories and prior full-test use cannot be ruled out.',
                    'Noncanonical identities without recoverable official line/question text remain unresolved.'])


def select_cohort(test_identities, excluded_ids, excluded_questions, n=500):
    remaining = {}
    for row in test_identities:
        norm = normalize(row['question'])
        if row['id'] in excluded_ids or norm in excluded_questions:
            continue
        if norm not in remaining or row['physical_line'] < remaining[norm]['physical_line']:
            remaining[norm] = row
    eligible = sorted(remaining.values(), key=lambda row: (
        hashlib.sha256(('astra-round2-3hop-20261217-v1|' + row['id']).encode()).digest(), row['id']))
    return eligible[:n] if len(eligible) >= n else [], len(eligible)


def bootstrap(rows, primary, control='B', *, seed=6122618, stratified=False):
    by = {(r['approach'], r['id']): r for r in rows}
    rng = np.random.default_rng(seed)
    records = [r for r in rows if r['approach'] == primary]
    result = dict(n=len(records), primary=primary, bootstrap_replicates=10000, seed=seed)
    if stratified:
        groups=[[i for i,r in enumerate(records) if r['hop']==h] for h in sorted({r['hop'] for r in records})]
        indices=np.concatenate([np.array(g)[rng.integers(0,len(g),(10000,len(g)))] for g in groups],axis=1)
    else:
        indices = rng.integers(0, len(records), (10000, len(records)))
    result['stratified_within_hops']=stratified
    for field in ('f1', 'em', 'recall'):
        values = np.array([r[field] for r in records])
        result[field] = float(values.mean())
        result[field + '_ci95'] = np.percentile(values[indices].mean(axis=1), [2.5, 97.5]).tolist()
        delta = values - np.array([by[control, r['id']][field] for r in records])
        result[field + '_delta'] = float(delta.mean())
        result[field + '_delta_ci95'] = np.percentile(delta[indices].mean(axis=1), [2.5, 97.5]).tolist()
    result['point_target_pass'] = result['f1'] >= .75
    result['lower_bound_target_pass'] = result['f1_ci95'][0] >= .75
    return result


def verify_run(output, data):
    """Reconstruct saved proofs from base + manifest, independently of routing."""
    import pickle
    from capsule_3hop_campaign import load_common
    from capsule_generation_ablation import index_build
    from score_microsoft_comparison import pack_capsules
    from src.adapters.datasets.metaqa import _entity_id
    from benchmark_capsule_paths import BUILD, ROOT, load_plans
    graph,costs,header=load_common(data)
    with BUILD.open('rb') as handle: build=pickle.load(handle)
    manifest=json.loads((output/'extension_manifest.json').read_text())
    extension_check=verify_extensions(build.capsules,graph.edges,costs,manifest)
    caps=sorted(build.capsules,key=lambda c:c.id)
    edges=list(graph.edges)
    cap_position={c.id:i for i,c in enumerate(caps)}
    original=[c.edge_ids for c in caps]
    augmented=[c.edge_ids|set(manifest['hosts'].get(c.id,{}).get('edges',[])) for c in caps]
    nodes=[c.node_ids|set(manifest['hosts'].get(c.id,{}).get('nodes',[])) for c in caps]
    index=index_build(build)
    historical={}
    from itertools import islice
    with (ROOT/'artifacts/cache/capsule_paths/astra_paths_v2/evidence_audit.jsonl').open() as handle:
        # v2 serializes exactly 900 DEV records first; never advance into TEST
        # before the create-exclusive freeze. Full read is post-lock only.
        source=handle if (output/'selection_lock.json').exists() else islice(handle,900)
        for line in source:
            item=json.loads(line)
            if not (output/'selection_lock.json').exists(): assert ':dev:' in item['id']
            if item['mode']=='B': historical[item['id']]=item['facts']
    dev=json.loads((output/'dev_results.json').read_text())
    ids=json.loads((output/'dev_identity.json').read_text())['ids']
    matrix=verify_matrix(dev['rows'],ids,load_plans('dev'))
    assert matrix==json.loads((output/'independent_dev_audit.json').read_text())
    stage_records={'dev':dev['rows']}
    stage_samples={'dev':{r['id']:r for r in json.loads((output/'dev_samples.json').read_text())}}
    stage_plans={'dev':load_plans('dev')}
    for stage,result_name in (('regression','regression_all.json'),('confirmation','confirmation_results.json')):
        if (output/result_name).exists():
            stage_records[stage]=json.loads((output/result_name).read_text())['rows']
            if stage=='regression':
                stage_samples[stage]={r['id']:r for r in json.loads((ROOT/'artifacts/cache/hop_depth_indexed/samples.json').read_text())}
                stage_plans[stage]=load_plans('test')
            else:
                stage_samples[stage]={r['id']:r for r in json.loads((output/'cohort_manifest.json').read_text())['rows']}
                stage_plans[stage]=json.loads((output/'cohort_predictions.json').read_text())['rows']
    proof_rows=pairs=added_proofs=max_tokens=max_memberships=0
    for stage,records in stage_records.items():
        by={(r['approach'],r['id']):r for r in records if r['pass_index']==0}
        observed=set()
        for line in (output/f'{stage}_proofs.jsonl').open(encoding='utf8'):
            proof=json.loads(line);key=(proof['approach'],proof['id'])
            assert key not in observed;observed.add(key)
            row=by[key];facts=proof['facts'];version=proof['manifest_version']
            assert version==row['manifest_version']
            active_H=version!='base-v2'
            if active_H: assert proof['approach']=='H' and version==manifest['manifest_version']
            membership=augmented if active_H else original
            admitted=proof['admitted'];admitted_set=set(admitted)
            assert len(admitted_set)==len(admitted)<=64
            assert len(facts)==len({e for e,c,a in facts})==row['selected_facts']
            for e,c,added in facts:
                eid=edges[e];cid=caps[c].id
                assert cid in admitted_set and eid in membership[c]
                assert bool(added)==(eid not in original[c])
                assert not added or active_H
                if row['fallback']: assert eid in original[c] and not added
                added_proofs+=added
            assert digest_object([version,facts])==row['proof_sha256']
            assert digest_object([[e,c] for e,c,a in facts])==row['evidence_sha256']
            if proof['approach']=='B' and stage in ('dev','regression'):
                assert [[e,c] for e,c,a in facts]==historical[proof['id']], 'Archived B provenance mismatch'
            assert digest_object(sorted(row['prediction']))==row['prediction_sha256']
            tokens=header+sum(costs[edges[e]] for e,c,a in facts)
            assert tokens==row['context_tokens']<=32000
            opened=sum(len(membership[cap_position[c]]) for c in admitted_set)
            assert opened==row['opened_memberships']<=204800
            assert opened==row['admitted_payload_memberships']
            candidate=set().union(*(membership[cap_position[c]] for c in admitted_set))
            assert len(candidate)==row['candidate_facts']
            assert row['extra_capsules']<=32 and row['inspected_pairs']<=40000
            assert max(row['widths'])<=128
            assert row['posting_requests_step2']<=512 and row['posting_requests_step3']<=128
            if row['fallback']:
                sample=stage_samples[stage][row['id']]
                seed=_entity_id(re.search(r'\[([^]]+)\]',sample['question']).group(1))
                pool=index.exact_seed_candidates(seed_node_ids=[seed],limit=32,query_vector=[])
                allowed,used=pack_capsules(pool,costs,32000,header)
                assert allowed=={edges[e] for e,c,a in facts} and used==tokens
                assert row['base_seed_memberships']==sum(seed in cap.node_ids for cap in caps)
            max_tokens=max(max_tokens,tokens);max_memberships=max(max_memberships,opened)
            proof_rows+=1;pairs+=len(facts)
        assert observed==set(by),'Missing or extra proof rows'
        recalculated=summarize(records)
        if stage=='dev': assert recalculated==dev['summary']
        else:
            name='regression_all.json' if stage=='regression' else 'confirmation_results.json'
            assert recalculated==json.loads((output/name).read_text())['summary']
    return dict(passed=True,extension=extension_check,dev_rows=2700,repeat_pairs=900,
        verified_proof_rows=proof_rows,verified_edge_capsule_pairs=pairs,added_edge_proofs=added_proofs,
        max_context_tokens=max_tokens,max_opened_memberships=max_memberships,
        fallback_base_evidence_verified=True,violations=0)
