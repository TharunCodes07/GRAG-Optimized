"""Build TRAIN-only, source-grounded Laya evidence choices; never load a model.

The separate index carries annotations, provenance and labels' justification. The
SDK row carries only state/questions/gold. See docs/combined_planner_dataset.md.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import shutil
import sys

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', USE_TF='0',
                  TOKENIZERS_PARALLELISM='false', PYTHONDONTWRITEBYTECODE='1')
PRIOR = Path('C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/t3-83132351-7e5f2ef85482e935/artifacts/cache/laya_followup')
DATA = Path('D:/Coding/S7/Final - yr - multi sub/data/datasets')
HISTORY = Path('D:/Coding/S7/grag-semantic-fix/reports')
OUT = ROOT / 'artifacts/cache/combined_graph_planner_v1'
SDK_REVISION = '309f865eb2373ffaf1b9e375f30496841492d7b0'
BASE_REVISION = '246177e5cb70334c9831c0730864a93c836aac8f'
SEED = 281128
INSTRUCTION = ('Select every required supporting fact in one bundle to answer the question. '
               'Choose none if no supplied bundle is sufficient. Do not answer the question.')
NONE = 'none: no supplied bundle has sufficient evidence'
HELD_COMPOSITIONS = {
    (('starred_actors', 'in'), ('directed_by', 'out')),
    (('directed_by', 'in'), ('written_by', 'out')),
}


def dumps(x):
    return json.dumps(x, ensure_ascii=True, sort_keys=False, separators=(',', ':'))


def digest(x):
    return hashlib.sha256((x if isinstance(x, str) else dumps(x)).encode('utf8')).hexdigest()


def filehash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def norm(x):
    return ' '.join(re.findall(r'\w+', str(x).casefold()))


def words(x):
    return set(norm(x).split()) - {'the', 'of', 'a', 'an', 'in', 'and', 'is', 'was', 'to', 'by', 'on', 'for', 'which', 'what'}


def masked(text, entities=()):
    text = text.casefold()
    names = sorted({e.casefold() for e in entities if len(e)>1}, key=lambda x: (-len(x), x))
    if names:
        text = re.sub(r'(?<!\w)(?:'+'|'.join(re.escape(e) for e in names)+r')(?!\w)', ' ENTITY ', text)
    text = re.sub(r'\[[^]]+\]', ' ENTITY ', text)
    return norm(re.sub(r'\d+', ' NUMBER ', text))


def template_for(question, entities=()):
    # A deterministic heuristic, not a semantic paraphrase detector or NER model.
    caps = re.findall(r'\b[A-Z][\w\-]*(?:\s+[A-Z][\w\-]*)*', question)
    return masked(question, list(entities) + caps)


def partition(question):
    n = int(hashlib.sha256(' '.join(question.casefold().split()).encode()).hexdigest()[:8], 16) % 100
    return 'train' if n < 80 else 'dev' if n < 90 else 'test'


def split_for(source, template, plan=()):
    if source == 'metaqa':
        if any(r == 'has_tags' for r, d in plan):
            return 'schema_holdout'
        if any(tuple(plan[i:i+2]) in HELD_COMPOSITIONS for i in range(len(plan)-1)):
            return 'composition_holdout'
    b = int(digest(source + ':' + template)[:8], 16) % 100
    return 'wording_holdout' if b < 10 else 'validation' if b < 20 else 'train'


def load_exclusions(prior, history):
    historical, seen_checkpoint, paths = set(), set(), []
    for p in sorted(history.rglob('retrieval_records.jsonl')):
        paths.append(p)
        for line in p.read_text(encoding='utf8').splitlines():
            r = json.loads(line)
            historical.add(str(r['sample_id']))
    for p in sorted((prior / 'run').glob('*.jsonl')):
        if p.name not in {'train.jsonl', 'validation.jsonl', 'template.jsonl', 'composition.jsonl', 'natural_dev.jsonl', 'wiki_train.jsonl', 'wiki_validation.jsonl'}:
            continue
        paths.append(p)
        for line in p.read_text(encoding='utf8').splitlines():
            m = json.loads(line).get('metadata', {})
            if m.get('id'):
                seen_checkpoint.add(str(m['id']))
    # Prior document-gate test questions are also excluded even though they
    # should already be outside each source's training partition.
    for p in sorted((prior/'run/document_transfer').rglob('*.json')):
        if p.name not in {'protocol.json', 'sample.json', 'sample_ids.json', 'frozen_cases.json'}:
            continue
        paths.append(p)
        def walk(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    if k in {'id', 'sample_id'} and isinstance(v, str):
                        historical.add(v)
                    if k == 'sample_ids' and isinstance(v, list):
                        historical.update(str(z) for z in v)
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(json.loads(p.read_text(encoding='utf8')))
    return historical, seen_checkpoint, paths


def official_question_exclusions(data):
    """Read held-out question/ID columns ONLY, never support or answer labels."""
    from datasets import load_from_disk
    qnorms, ids, paths = set(), set(), set()
    for p in sorted((data/'metaqa').rglob('qa_*.txt')):
        if p.name not in {'qa_dev.txt','qa_test.txt'}:
            continue
        paths.add(p)
        for line in p.read_text(encoding='utf8').splitlines():
            qnorms.add(norm(line.split('\t',1)[0]))
    wiki = data/'2WikiMultiHopQA'
    for split in ('validation','test'):
        p = wiki/split
        if p.exists():
            ds = load_from_disk(str(p))
            qnorms.update(norm(q) for q in ds['question'])
            ids.update(str(x) for x in ds['id'])
            paths.update(p.glob('*'))
    return qnorms, ids, paths


class KB:
    def __init__(self, path):
        self.path = path
        self.facts = [tuple(s.split('|')) for s in path.read_text(encoding='utf8').splitlines()]
        self.adj = defaultdict(lambda: defaultdict(list))
        for i, (a, r, b) in enumerate(self.facts):
            self.adj[a][(r, 'out')].append((b, i))
            self.adj[b][(r, 'in')].append((a, i))

    def execute(self, seed, plan, allowed=None, limit=20000):
        frontier = {seed: ()}
        # Keep distinct used-fact histories. Never prune on entity alone: that
        # can erase a valid inverse repeat using a different fact.
        frontier = [(seed, ())]
        visits = 0
        for step in plan:
            nxt = []
            for a, used in frontier:
                for b, line in self.adj[a].get(tuple(step), []):
                    visits += 1
                    if visits > limit:
                        raise ValueError('kb_execution_budget')
                    if line not in used and (allowed is None or line in allowed):
                        nxt.append((b, used + (line,)))
            frontier = nxt
        result = {}
        for b, used in frontier:
            result.setdefault(b, used)
        return result

    def unit(self, i):
        a, r, b = self.facts[i]
        return dict(key='kb:' + str(i), title='Fact', text=f'{a} | {r} | {b}',
                    origin=dict(path=str(self.path), kb_line_zero_based=i, triple=[a, r, b]))


def unit(title, text, origin):
    identity = [norm(title),norm(text)]
    if origin.get('url'):
        identity += [origin['url'],date_identity(origin.get('published_at'))]
    return dict(key=digest(identity), title=title, text=text, origin=origin)


def date_identity(value):
    """The corpus uses naive UTC; annotations use ISO UTC for the same time."""
    if not value:
        return ''
    try:
        dt = datetime.fromisoformat(value.replace('Z','+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        return value


def ranked(question, units):
    q = words(question)
    return sorted(units, key=lambda u: (-len(q & words(u['title']+' '+u['text'])) / max(1, len(q)), u['key']))


def unique_units(units):
    return list({u['key']: u for u in units}.values())


def metaqa(data, cap, excluded, stats):
    from src.adapters.datasets.metaqa_schema import directed_relations
    root = data/'metaqa'
    kb = KB(sorted(root.rglob('kb.txt'))[0])
    source_paths = {kb.path, root/'LICENSE.txt', root/'README.md'}
    pool = defaultdict(list)
    reservoir_counts = Counter()
    reservoir_rng = random.Random(SEED)
    per_plan_cap = max(12, cap//20)
    # NTM is a source paraphrase, aligned row-for-row with vanilla. Both are
    # read and inventoried, but keep at most one variant per fact family.
    for hop in (1, 2, 3):
        tp = sorted(root.rglob(f'{hop}-hop/qa_train_qtype.txt'))[0]
        types = tp.read_text(encoding='utf8').splitlines()
        source_paths.add(tp)
        for variant in ('vanilla', 'ntm'):
            qp = sorted(root.rglob(f'{hop}-hop/{variant}/qa_train.txt'))[0]
            lines = qp.read_text(encoding='utf8').splitlines()
            assert len(lines) == len(types)
            source_paths.add(qp)
            for i, (line, typ) in enumerate(zip(lines, types)):
                question, answers = line.split('\t', 1)
                plan = tuple((r.lower(), d) for r, d in directed_relations(typ))
                assert len(plan) == hop
                stats['observed_metaqa'][dumps(plan)] += 1
                # Prefer a deterministic variant without multiplying identical
                # fact families by paraphrases. Types align with both variants.
                if (int(digest(f'{hop}:{i}')[:8], 16) % 2 == 0) != (variant == 'vanilla'):
                    continue
                qid = f'metaqa:{hop}-hop:{variant}:train:{i}'
                canonical_id = f'metaqa:{hop}-hop:vanilla:train:{i}'
                if qid in excluded or canonical_id in excluded:
                    stats['drops']['metaqa_prior_id'] += 1
                    continue
                seed = re.search(r'\[([^]]+)\]', question)
                if not seed:
                    stats['drops']['metaqa_missing_entity'] += 1
                    continue
                key = dumps(plan)
                reservoir_counts[key] += 1
                slot = len(pool[key]) if len(pool[key]) < per_plan_cap else reservoir_rng.randrange(reservoir_counts[key])
                if slot >= per_plan_cap:
                    continue
                template = masked(question)
                item = dict(id=qid, source='metaqa', category=f'{hop}hop',
                    question=question, answers=answers.split('|'), plan=plan, seed=seed[1],
                    template=template, row=i, source_path=str(qp), qtype_path=str(tp), variant=variant,
                    official_split='train', family=digest([hop, i]))
                if slot == len(pool[key]):
                    pool[key].append(item)
                else:
                    pool[key][slot] = item
    chosen = []
    rng = random.Random(SEED)
    for bucket in pool.values():
        rng.shuffle(bucket)
    while len(chosen) < cap and any(pool.values()):
        for key in sorted(pool):
            if pool[key] and len(chosen) < cap:
                chosen.append(pool[key].pop())
    for row in chosen:
        try:
            proof = kb.execute(row['seed'], row['plan'])
            if {norm(x) for x in proof} != {norm(x) for x in row['answers']}:
                raise ValueError('metaqa_annotation_kb_answer_mismatch')
            support = sorted({i for used in proof.values() for i in used})
            if not 1 <= len(support) <= 12:
                raise ValueError('metaqa_support_size')
            # Different source row IDs/NTM wordings may ask about the exact
            # same fact family. Group by complete proof union, not row ID.
            row['family'] = digest(support)
            near = set(support)
            # Runtime pool uses question-linked entity only, no target path.
            frontier = {row['seed']}
            candidates = set()
            for _ in range(3):
                after = set()
                for a in sorted(frontier):
                    for edges in kb.adj[a].values():
                        for b, i in edges:
                            candidates.add(i)
                            after.add(b)
                            if len(candidates) >= 256:
                                break
                        if len(candidates) >= 256:
                            break
                    if len(candidates) >= 256:
                        break
                frontier = after
                if len(candidates) >= 256:
                    break
            near.update(candidates)
            row.update(support=[kb.unit(i) for i in support],
                       pool=[kb.unit(i) for i in sorted(candidates)],
                       witnesses={a:list(v) for a, v in proof.items()},
                       entities=sorted({x for i in near for x in (kb.facts[i][0], kb.facts[i][2])}), kb=kb)
            yield row, source_paths
        except ValueError as e:
            stats['drops'][str(e)] += 1


def wiki(data, cap, excluded, stats):
    from datasets import load_from_disk
    path = data/'2WikiMultiHopQA/train'
    ds = load_from_disk(str(path))
    stats['raw_counts']['2wiki_train'] = len(ds)
    types = ds['type']
    stats['observed_2wiki'].update(types)
    buckets = defaultdict(list)
    for i, typ in enumerate(types):
        buckets[typ].append(i)
    rng = random.Random(SEED)
    for b in buckets.values():
        rng.shuffle(b)
    indices = []
    while len(indices) < cap and any(buckets.values()):
        for k in sorted(buckets):
            if buckets[k] and len(indices) < cap:
                indices.append(buckets[k].pop())
    for index in indices:
        row = ds[index]
        qid = str(row['id'])
        if qid in excluded:
            stats['drops']['2wiki_prior_id'] += 1
            continue
        titles, sentences = row['context']['title'], row['context']['sentences']
        if len(set(titles)) != len(titles):
            stats['drops']['2wiki_ambiguous_duplicate_title'] += 1
            continue
        pool, by_ref = [], {}
        for ai, (title, ss) in enumerate(zip(titles, sentences)):
            ah = digest([title, ss])
            stats['article_versions'][norm(title)].add(ah)
            for si, text in enumerate(ss):
                if not text.strip():
                    continue
                u = unit(title, text, dict(path=str(path), row=index, id=qid, article_index=ai,
                         title=title, article_sha256=ah, sentence_index=si, exact_span=[0, len(text)]))
                by_ref[(title, si)] = u
                pool.append(u)
        refs = list(zip(row['supporting_facts']['title'], row['supporting_facts']['sent_id']))
        if not refs or any(tuple(r) not in by_ref for r in refs):
            stats['drops']['2wiki_invalid_support_ref'] += 1
            continue
        support = unique_units([by_ref[tuple(r)] for r in refs])
        triples = row.get('evidences') or []
        stats['duplicate_2wiki_evidence_rows'] += len(triples)-len({tuple(t) for t in triples})
        entities = titles + [str(v) for t in triples for v in (t[0], t[2])]
        template = template_for(row['question'], entities)
        yield dict(id=qid, source='2wiki', category=row['type'], question=row['question'],
                   answers=[row['answer']], support=support, pool=unique_units(pool), entities=entities,
                   template=template, row=index, source_path=str(path), official_split='train',
                   annotation_triples=triples, family=digest(sorted(u['key'] for u in support))), set(path.glob('*'))


def find_normalized_span(body, fact):
    tokens = list(re.finditer(r'\w+', body))
    text = ' '.join(t[0].casefold() for t in tokens)
    needle = norm(fact)
    hit = re.search(r'(?<!\w)' + re.escape(needle) + r'(?!\w)', text)
    if not hit:
        return None
    # Map a normalized token interval back to the original full quoted span.
    start = text[:hit.start()].count(' ')
    count = len(needle.split())
    return tokens[start].start(), tokens[start+count-1].end()


def rag(data, excluded, stats):
    from datasets import load_from_disk
    path = data/'MultiHop-RAG'
    qa = load_from_disk(str(path/'qa/train'))
    corpus = list(load_from_disk(str(path/'corpus/train')))
    urls = defaultdict(list)
    corpus_units = []
    for ci, doc in enumerate(corpus):
        urls[doc['url']].append((ci, doc))
        # Question-only runtime retrieval: deterministic full sentences, not
        # gold-derived snippets. Preserve offsets and article date metadata.
        body = doc['body']
        for match in re.finditer(r'[^\n.!?]+(?:[.!?]+|$)', body):
            text = match[0].strip()
            if len(text.split()) < 8 or len(text) > 1800:
                continue
            start = match.start()+len(match[0])-len(match[0].lstrip())
            corpus_units.append(unit(doc['title'], text, dict(path=str(path/'corpus/train'), corpus_row=ci,
                url=doc['url'], published_at=doc['published_at'], body_sha256=digest(body),
                body_span=[start, start+len(text)])))
    stats['raw_counts']['rag_corpus'] = len(corpus)
    stats['rag_duplicate_urls'] = sum(len(v)-1 for v in urls.values())
    # An inverted index keeps sequential lexical retrieval bounded and fast.
    inverted = defaultdict(set)
    for ui, u in enumerate(corpus_units):
        for w in words(u['title']+' '+u['text']):
            inverted[w].add(ui)
    for index, r in enumerate(qa):
        part = partition(r['query'])
        stats['rag_partitions'][part] += 1
        if part != 'train':
            continue
        stats['observed_rag'][r['question_type']] += 1
        qid = f'multihop-rag:train:{index}'
        if qid in excluded:
            stats['drops']['rag_prior_id'] += 1
            continue
        support = []
        bad = False
        for ei, ev in enumerate(r['evidence_list']):
            matches = []
            for ci, doc in urls.get(ev['url'], []):
                span = find_normalized_span(doc['body'], ev['fact'])
                if span:
                    a, b = span
                    u = unit(doc['title'], doc['body'][a:b], dict(path=str(path/'corpus/train'), corpus_row=ci,
                        url=ev['url'], published_at=ev['published_at'], body_span=[a,b],
                        body_sha256=digest(doc['body']), annotation_fact=ev['fact'], evidence_index=ei,
                        normalization='casefold word-token equality'))
                    matches.append(u)
            if not matches:
                bad = True
                break
            support.append(matches[0])
        if bad:
            stats['drops']['rag_fact_not_in_corpus'] += 1
            continue
        counts = Counter(i for w in words(r['query']) for i in inverted.get(w, ()))
        pool = [corpus_units[i] for i, _ in sorted(counts.items(), key=lambda x:(-x[1], corpus_units[x[0]]['key']))[:32]]
        entities = [ev['title'] for ev in r['evidence_list']]
        yield dict(id=qid, source='multihop_rag', category=r['question_type'], question=r['query'],
            answers=[r['answer']], support=unique_units(support), pool=pool, entities=entities,
            template=template_for(r['query'], entities), row=index, source_path=str(path/'qa/train'),
            official_split='repository_hash_train', is_null=r['question_type']=='null_query',
            family=digest(norm(r['query']) if not support else sorted(u['key'] for u in support))), set((path/'qa/train').glob('*')) | set((path/'corpus/train').glob('*'))


def coverage(bundle, support):
    # Full normalized quote containment also recognizes duplicate source versions
    # and a runtime sentence containing an annotated fact plus punctuation.
    covered = set()
    for s in support:
        compatible = [u for u in bundle if norm(s['title']) == norm(u['title']) and
            (not s['origin'].get('url') or s['origin'].get('url') == u['origin'].get('url')) and
            (not s['origin'].get('published_at') or date_identity(s['origin'].get('published_at')) == date_identity(u['origin'].get('published_at')))]
        if any(norm(s['text']) in norm(u['text']) for u in compatible):
            covered.add(s['key'])
            continue
        if 'body_span' not in s['origin']:
            continue
        # Sentence splitting can cut an atomic annotation at abbreviations or
        # sentence boundaries. Recognize a fact jointly covered by quoted
        # pieces from its actual source span. Require every WORD in the source
        # span to occur at its correct original offset, never stitch unrelated
        # occurrences together. Ignorable gaps may contain punctuation only.
        start,end = s['origin']['body_span']
        intervals = [u['origin']['body_span'] for u in compatible if 'body_span' in u['origin']]
        needed = [(start+t.start(),start+t.end()) for t in re.finditer(r'\w+',s['text'])]
        if needed and all(any(a<=x and y<=b for a,b in intervals) for x,y in needed):
            covered.add(s['key'])
    return covered


def bundles_for(row, policy):
    if policy == 'question_only':
        # No annotation enters this candidate supplier; support used only by
        # the caller to score the returned bundles. Fixed bounded widths are
        # independent of support count, category or answer annotations.
        pool, title_counts = [], Counter()
        for u in ranked(row['question'], row['pool']):
            title = norm(u['title'])
            if row['source'] != 'metaqa' and title_counts[title] >= 2:
                continue
            pool.append(u)
            title_counts[title] += 1
            if len(pool) == 12:
                break
        widths = (2, 3, 4, 6)
        candidates = []
        qwords = words(row['question'])
        scores = [words(u['title']+' '+u['text']) & qwords for u in pool]
        for width in widths:
            combos = list(itertools.combinations(range(len(pool)),width))
            # A question-only lexical union plus article diversity can collect
            # complementary sources. At most 2,497 combinations for 12 units.
            combos.sort(key=lambda c:(-len(set().union(*(scores[j] for j in c))),
                -len({pool[j]['title'] for j in c}), sum(c), c))
            candidates.extend([[pool[j] for j in c] for c in combos[:1 if width==6 else 2]])
        return candidates
    support = row['support']
    if not support:
        return []
    rng = random.Random(int(digest(row['id']+policy)[:16], 16))
    n = len(support)
    negatives = [u for u in ranked(row['question'], row['pool'])
                 if not coverage([u], support)]
    if len(negatives) < n+2:
        raise ValueError('too_few_distinct_distractors')
    # Every option has the same number of facts; add one irrelevant padding
    # fact to positives too, avoiding an all/longest-bundle shortcut.
    result = [support+[negatives[0]], support+[negatives[1]]]
    for missing in range(min(n, 3)):
        kept = support[:missing]+support[missing+1:]
        result.append(kept+[negatives[missing % len(negatives)], negatives[(missing+2) % len(negatives)]])
    result.append(negatives[:n+1])
    rng.shuffle(result)
    return result


def render(row, candidates, policy, omit=False):
    support = row['support']
    is_null = row.get('is_null', False)
    # Null has no verifiable supporting span. Preserve it separately for future
    # source-unanswerability audits; do not turn empty annotations into a
    # sufficient-evidence label or teach all null questions to abstain.
    if is_null:
        raise ValueError('null_unsupervised_audit_only')
    by_key, choices, seen = {}, [], set()
    for bundle in candidates:
        bundle = unique_units(bundle)
        key = tuple(sorted(u['key'] for u in bundle))
        if not key or key in seen:
            continue
        seen.add(key)
        valid = coverage(bundle, support) == {s['key'] for s in support}
        if row['source'] == 'metaqa':
            allowed = {u['origin']['kb_line_zero_based'] for u in bundle}
            reached = row['kb'].execute(row['seed'], row['plan'], allowed=allowed)
            valid = {norm(x) for x in reached} == {norm(x) for x in row['answers']}
        if omit and valid:
            continue
        choices.append((bundle, valid))
        by_key.update({u['key']:u for u in bundle})
    if len(choices) < 2:
        raise ValueError('too_few_bundles')
    rng = random.Random(int(digest(row['id']+policy+str(omit))[:16], 16))
    units = sorted(by_key.values(), key=lambda u:u['key'])
    rng.shuffle(units)
    passage_ids = rng.sample(range(10, 99), len(units))
    passage_map = {u['key']:f'P{i}' for u,i in zip(units, passage_ids)}
    state = 'Question: '+row['question']+'\nEvidence:\n'+'\n'.join(
        f"{passage_map[u['key']]} [{u['title']}]"+
        (f" (published {u['origin']['published_at']})" if u['origin'].get('published_at') else '')+
        ': '+u['text'] for u in units)
    choices.append((None, not any(valid for b,valid in choices)))
    rng.shuffle(choices)
    labels = rng.sample(range(100, 999), len(choices))
    criteria, valid_labels, mapping = {}, [], {}
    for label, (bundle, valid) in zip(labels, choices):
        label = f'o{label}'
        refs = sorted((passage_map[u['key']] for u in bundle)) if bundle is not None else []
        criteria[label] = 'Use '+', '.join(refs) if bundle is not None else NONE
        mapping[label] = [u['key'] for u in bundle] if bundle is not None else None
        if valid:
            valid_labels.append(label)
    record = dict(state=state, questions={'evidence':dict(type='choice', instructions=INSTRUCTION, criteria=criteria)},
                  gold={'evidence':{'probabilities':{k:float(k in valid_labels)/len(valid_labels) for k in criteria}}})
    rid = digest([row['source'], row['id'], policy, omit])[:24]
    best = max(len(coverage(b, support)) for b,v in choices if b is not None)
    index = {k:v for k,v in row.items() if k not in {'kb', 'pool', 'support', 'entities'}}
    index.update(record_id=rid, policy=policy, deliberate_omission=omit, task_type='grounded_evidence_bundle',
        input_sha256=digest(dict(state=state, questions=record['questions'])), option_map=mapping,
        passages={passage_map[u['key']]:u for u in units}, required_support=support, valid_labels=valid_labels,
        annotation_support_coverage='complete' if best==len(support) else 'partial' if best else 'none',
        best_annotation_support_recall=best/len(support), none_target=all(mapping[k] is None for k in valid_labels))
    return record, index


def setup_tokenizer(prior, out):
    from transformers import AutoTokenizer
    target = out/'tokenizer'
    target.mkdir(exist_ok=True)
    for f in (prior/'base/tokenizer').glob('*'):
        if f.is_file() and f.stat().st_size < 20_000_000:
            shutil.copyfile(f, target/f.name)
    sys.path.insert(0, str(prior/'source'))
    return AutoTokenizer.from_pretrained(str(target), local_files_only=True)


def packing_audit(tok, record):
    from laya.common import build_sequence, build_head
    from laya.train import to_internal, items_from_rows, encode_item
    q = to_internal('evidence', record['questions']['evidence'])
    # Options contain references; full evidence is in state. SDK individually
    # caps options at 48 tokens, so check the actual post-cap rendering.
    raw_options = [' '+k+': '+v for k,v in record['questions']['evidence']['criteria'].items()]
    if any(len(tok.encode(s, add_special_tokens=False)) > 47 for s in raw_options):
        raise ValueError('option_sdk_cap')
    head, markers, opts = build_head(tok, q, 256)
    if opts['options_distinct'] != opts['options'] or opts['tokens_per_option'] is not None:
        raise ValueError('option_collision_or_head_clipping')
    state_ids = tok.encode(record['state'], add_special_tokens=False)
    total = len(head)+len(state_ids)+1
    bucket = next((b for b in (128,256,512,1024,2048,4096) if total <= b), None)
    if bucket is None:
        raise ValueError('overflow_4096')
    ids, markers, opts, trunc = build_sequence(tok, record['state'], q, bucket, 256,
        return_stats=True, return_truncation_stats=True)
    if trunc['truncated'] or len(ids) != total or len(set(markers)) != len(markers):
        raise ValueError('packing_truncation')
    items, skipped = items_from_rows(tok, [record], bucket, 256)
    assert not skipped and len(items)==1, skipped
    encoded = encode_item(tok, items[0], bucket, 256)
    assert encoded['ids'] == ids and encoded['markers'] == markers
    perm = list(reversed(range(len(markers))))
    shuffled = encode_item(tok, items[0], bucket, 256, perm)
    assert shuffled['target'] == [encoded['target'][i] for i in perm]
    # Each marker must actually name its intended option after permutation.
    assert len(set(shuffled['markers'])) == len(markers)
    return dict(tokens=total, bucket=bucket, max_len=bucket, head_max_len=256,
                sdk_compatible=True, shuffled_target_checked=True)


def canonical_input(record, index):
    # Ignore arbitrary IDs and order, but preserve question and full evidence.
    units = {u['key']:u for u in index['passages'].values()}
    masked_units = {k:masked(u['title']+' '+u['text'], index.get('mask_entities', [])) for k,u in units.items()}
    opts = sorted(dumps(sorted(masked_units[k] for k in v)) if v is not None else 'NONE'
                  for v in index['option_map'].values())
    return digest([index['template'], opts])


def provenance_audit(index):
    """Re-read exact raw TRAIN quotes/facts, not just our copied metadata."""
    from datasets import load_from_disk
    from functools import lru_cache
    datasets, files, kb_objects = {}, {}, {}
    @lru_cache(maxsize=256)
    def row_at(path, row):
        if path not in datasets:
            datasets[path] = load_from_disk(path)
        return datasets[path][row]
    verified = set()
    facts_checked = spans_checked = witnesses_checked = 0
    for i in index:
        for u in list(i['passages'].values())+i['required_support']:
            o = u['origin']
            key = digest([o,u['text']])
            if key in verified:
                continue
            verified.add(key)
            if 'kb_line_zero_based' in o:
                if o['path'] not in files:
                    files[o['path']] = Path(o['path']).read_text(encoding='utf8').splitlines()
                raw = files[o['path']][o['kb_line_zero_based']]
                assert raw.split('|')==o['triple']
                assert ' | '.join(o['triple'])==u['text']
                facts_checked += 1
            elif 'sentence_index' in o:
                raw = row_at(o['path'], o['row'])
                ai, si = o['article_index'], o['sentence_index']
                assert raw['id']==o['id']
                assert raw['context']['title'][ai]==u['title']
                assert raw['context']['sentences'][ai][si]==u['text']
                assert digest([u['title'],raw['context']['sentences'][ai]])==o['article_sha256']
                spans_checked += 1
            else:
                raw = row_at(o['path'],o['corpus_row'])
                a,b = o['body_span']
                assert raw['body'][a:b]==u['text'] and raw['title']==u['title']
                assert raw['url']==o['url'] and digest(raw['body'])==o['body_sha256']
                if 'annotation_fact' in o:
                    assert norm(u['text'])==norm(o['annotation_fact'])
                spans_checked += 1
        if i['source']=='metaqa':
            path = i['required_support'][0]['origin']['path']
            if path not in kb_objects:
                kb_objects[path] = KB(Path(path))
            kb = kb_objects[path]
            for answer, used in i['witnesses'].items():
                assert len(used)==len(i['plan']) and len(used)==len(set(used))
                node = i['seed']
                for line,(relation,direction) in zip(used,i['plan']):
                    a,r,b = kb.facts[line]
                    assert r==relation
                    assert node==(a if direction=='out' else b)
                    node=b if direction=='out' else a
                assert node==answer
                witnesses_checked += 1
        elif i['source']=='2wiki':
            raw = row_at(i['source_path'],i['row'])
            refs = set(zip(raw['supporting_facts']['title'],raw['supporting_facts']['sent_id']))
            assert {(u['title'],u['origin']['sentence_index']) for u in i['required_support']}==refs
            assert raw['question']==i['question'] and raw['evidences']==i['annotation_triples']
        else:
            raw = row_at(i['source_path'],i['row'])
            assert partition(raw['query'])=='train' and raw['query']==i['question']
            assert len(i['required_support'])==len(raw['evidence_list'])
            for u in i['required_support']:
                assert raw['evidence_list'][u['origin']['evidence_index']]['fact']==u['origin']['annotation_fact']
    return dict(unique_facts=facts_checked, unique_source_spans=spans_checked, fact_identity_direction_witnesses=witnesses_checked)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2)+'\n', encoding='utf8')


def build(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    tok = setup_tokenizer(args.prior, out)
    historical, checkpoint, history_paths = load_exclusions(args.prior, args.history)
    official_qnorms, official_ids, official_paths = official_question_exclusions(args.data)
    excluded = historical | checkpoint | official_ids
    stats = dict(drops=Counter(), raw_counts={}, observed_metaqa=Counter(), observed_2wiki=Counter(),
        observed_rag=Counter(), article_versions=defaultdict(set), duplicate_2wiki_evidence_rows=0,
        rag_partitions=Counter())
    paths = set(history_paths) | official_paths
    paths.update((args.prior/'source/laya'/n) for n in ('train.py','common.py','agent.py','__init__.py'))
    paths.update((args.prior/'base/tokenizer').glob('*'))
    writers, counts, sources, categories, lengths = {}, Counter(), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    families, qnorms, templates = {}, {}, {}
    exact_inputs, masked_inputs, target_signatures = set(), set(), {}
    records, indices, nulls = [], [], []
    generators = (metaqa(args.data, args.metaqa, excluded, stats), wiki(args.data, args.wiki, excluded, stats),
                  rag(args.data, excluded, stats))
    for generator in generators:
        print(dumps(dict(event='source_start', source=generator.gi_code.co_name)), flush=True)
        for row, source_paths in generator:
            paths.update(source_paths)
            if norm(row['question']) in official_qnorms:
                stats['drops']['official_heldout_question_overlap'] += 1
                continue
            # Split before any derivative is made. Identical support sets,
            # normalized wording and masked templates may never cross splits.
            split = split_for(row['source'], row['template'], row.get('plan', ()))
            row['split'] = split
            keys = [(families, row['source']+':'+row['family']),
                    (qnorms, norm(row['question'])), (templates, row['source']+':'+row['template'])]
            if any(k in table and table[k] != split for table,k in keys):
                stats['drops']['family_split_conflict'] += 1
                continue
            if norm(row['question']) in qnorms:
                stats['drops']['duplicate_normalized_question'] += 1
                continue
            if row.get('is_null'):
                nulls.append({k:v for k,v in row.items() if k not in {'pool', 'support', 'entities'}})
                continue
            # Fix one template for each exact fact family, even when it has
            # multiple paraphrases. Do not inflate count with those variants.
            family_key = row['source']+':'+row['family']
            if family_key in families:
                stats['drops']['duplicate_fact_family'] += 1
                continue
            for table,k in keys:
                table[k] = split
            policies = ['oracle_complete']
            # Unmodified question-only stratum on held-out questions only.
            if split != 'train':
                policies.append('question_only')
            for policy in policies:
                try:
                    candidates = bundles_for(row, policy)
                    record, idx = render(row, candidates, policy)
                    idx['mask_entities'] = row['entities']
                    key = canonical_input(record, idx)
                    del idx['mask_entities']
                    exact = idx['input_sha256']
                    if exact in exact_inputs or key in masked_inputs:
                        stats['drops']['duplicate_normalized_or_entity_masked_input'] += 1
                        continue
                    packing = packing_audit(tok, record)
                    exact_inputs.add(exact)
                    masked_inputs.add(key)
                    idx.update(packing=packing, canonical_masked_input_sha256=key)
                    destination = split if policy == 'oracle_complete' else split+'_question_only_audit'
                    records.append((destination, record))
                    indices.append(idx)
                    # Deliberate omission is a replacement of 8% of training
                    # examples, never a duplicate derivative counted as new Q.
                    if split == 'train' and int(digest(row['id'])[:8],16)%100 < 8:
                        omitted, oi = render(row, candidates, policy, omit=True)
                        oi['mask_entities'] = row['entities']
                        omit_key = canonical_input(omitted,oi)
                        del oi['mask_entities']
                        if omit_key in masked_inputs:
                            stats['drops']['duplicate_omission_input_kept_unmodified'] += 1
                            continue
                        masked_inputs.add(omit_key)
                        oi.update(packing=packing_audit(tok, omitted), canonical_masked_input_sha256=omit_key)
                        records[-1] = (destination, omitted)
                        indices[-1] = oi
                except ValueError as e:
                    stats['drops'][policy+':'+str(e)] += 1
            if len(indices) and len(indices)%1000 == 0:
                print(dumps(dict(event='built', records=len(indices), source=row['source'])), flush=True)
    # Deterministic interleave; no source ID or metadata is fed to the model.
    combined = list(zip(records, indices))
    random.Random(SEED).shuffle(combined)
    subset_ids = defaultdict(list)
    for (split, record), idx in combined:
        if split not in writers:
            writers[split] = (out/(split+'.jsonl')).open('w', encoding='utf8', newline='\n')
        writers[split].write(dumps(record)+'\n')
        counts[split] += 1
        sources[split][idx['source']] += 1
        categories[split][idx['source']+':'+idx['category']] += 1
        lengths[split][str(idx['packing']['bucket'])] += 1
        subset_ids[split].append(idx['record_id'])
    for f in writers.values():
        f.close()
    with (out/'provenance.jsonl').open('w', encoding='utf8', newline='\n') as f:
        for (_, _), idx in combined:
            f.write(dumps(idx)+'\n')
    with (out/'null_unanswerability_audit.jsonl').open('w', encoding='utf8', newline='\n') as f:
        for x in nulls:
            f.write(dumps(x)+'\n')
    # Short subset is an index, not repeated JSONL masquerading as more data.
    write_json(out/'subset_ids.json', {**dict(subset_ids), 'train_short_512':[
        i['record_id'] for (s,r),i in combined if s=='train' and i['packing']['tokens']<=512]})
    weights = {}
    for source, n in sources['train'].items():
        weights[source] = counts['train']/(len(sources['train'])*n)
    write_json(out/'sampling_weights.json', dict(policy='equal total mass per source; do not duplicate records', source_weights=weights))
    leave = {}
    for source in sorted(sources['train']):
        leave[source] = dict(train_ids=[i['record_id'] for (s,r),i in combined if s=='train' and i['source']!=source],
                            heldout_ids=[i['record_id'] for (s,r),i in combined if i['source']==source and i['policy']=='oracle_complete'],
                            boundary='fresh base only; exclude ALL source rows from training; global template grouping still heuristic')
    write_json(out/'leave_one_source_out.json', leave)
    sample = []
    for source in ('metaqa','2wiki','multihop_rag'):
        cats = sorted({i['category'] for (s,r),i in combined if i['source']==source})
        for cat in cats:
            (s,r), i = next(x for x in combined if x[1]['source']==source and x[1]['category']==cat and x[1]['policy']=='oracle_complete')
            sample.append(dict(record=r, provenance=i))
    write_json(out/'readable_samples.json', sample)
    # Hash raw files after read; never modify input datasets or checkpoints.
    source_hashes = [dict(path=str(p), bytes=p.stat().st_size, sha256=filehash(p)) for p in sorted(paths) if p.is_file()]
    stats['article_alias_audit'] = dict(normalized_titles=len(stats['article_versions']),
        titles_with_multiple_content_versions=sum(len(v)>1 for v in stats['article_versions'].values()),
        total_unique_title_content_versions=sum(len(v) for v in stats['article_versions'].values()))
    del stats['article_versions']
    write_json(out/'source_hashes.json', source_hashes)
    manifest = dict(version=1, seed=SEED, data=str(args.data), out=str(out), sdk_revision=SDK_REVISION,
        base_revision=BASE_REVISION, builder_sha256=filehash(Path(__file__)), source_hashes=source_hashes,
        prior_ids_excluded=len(checkpoint), historical_ids_excluded=len(historical),
        official_heldout_question_keys=len(official_qnorms), official_heldout_ids=len(official_ids), source_weights=weights,
        counts=dict(counts), sources=dict(sources), categories=dict(categories), token_buckets=dict(lengths),
        unique_questions=len({(i['source'],i['id']) for (s,r),i in combined}),
        per_source_unique_questions=dict(Counter(i['source'] for i in { (i['source'],i['id']):i for (s,r),i in combined}.values())),
        null_audit_questions=len(nulls), stats=stats)
    write_json(out/'manifest.json', manifest)
    audit(out, tok=tok, verify_sources=True)
    print(dumps(dict(event='complete', counts=counts, unique_questions=manifest['unique_questions'])), flush=True)


def audit(out, tok=None, verify_sources=False):
    manifest = json.loads((out/'manifest.json').read_text(encoding='utf8'))
    index = [json.loads(x) for x in (out/'provenance.jsonl').read_text(encoding='utf8').splitlines()]
    idx_by_hash = {i['input_sha256']:i for i in index}
    assert len(idx_by_hash) == len(index)
    if verify_sources:
        for s in manifest['source_hashes']:
            assert filehash(s['path']) == s['sha256'], s['path']
    provenance_checks = provenance_audit(index)
    groups, families, templates, canonical = defaultdict(set), defaultdict(set), defaultdict(set), defaultdict(set)
    positions, lengths, options, longest, omissions, candidate_coverage = Counter(), defaultdict(list), Counter(), [], Counter(), defaultdict(Counter)
    audit_kbs = {}
    seen = set()
    parse_count = 0
    for split, count in manifest['counts'].items():
        rows = (out/(split+'.jsonl')).read_text(encoding='utf8').splitlines()
        assert len(rows)==count
        for line in rows:
            r = json.loads(line)
            assert set(r)=={'state','questions','gold'}
            h = digest(dict(state=r['state'], questions=r['questions']))
            assert h not in seen
            seen.add(h)
            i = idx_by_hash[h]
            p = r['gold']['evidence']['probabilities']
            criteria = r['questions']['evidence']['criteria']
            assert set(p)==set(criteria)
            assert abs(sum(p.values())-1) < 1e-7 and all(0<=v<=1 for v in p.values())
            assert set(k for k,v in p.items() if v>0)==set(i['valid_labels'])
            assert len(set(criteria.values()))==len(criteria)
            required = i['required_support']
            units = {u['key']:u for u in i['passages'].values()}
            validity = {}
            for k,v in i['option_map'].items():
                if v is None:
                    assert criteria[k]==NONE
                else:
                    assert all(x in units for x in v)
                    if i['source']=='metaqa':
                        path = required[0]['origin']['path']
                        if path not in audit_kbs:
                            audit_kbs[path] = KB(Path(path))
                        allowed = {units[x]['origin']['kb_line_zero_based'] for x in v}
                        reached = audit_kbs[path].execute(i['seed'],i['plan'],allowed=allowed)
                        validity[k] = {norm(x) for x in reached}=={norm(x) for x in i['answers']}
                    else:
                        validity[k] = coverage([units[x] for x in v],required)=={u['key'] for u in required}
                    assert (p[k]>0)==validity[k]
                if p[k]>0:
                    positions[f'{len(p)}:{list(p).index(k)}'] += p[k]
            for k,v in i['option_map'].items():
                if v is None:
                    assert (p[k]>0)==(not any(validity.values()))
            if tok:
                assert packing_audit(tok,r)==i['packing']
            base_split = i['split']
            groups[(i['source'],i['id'])].add(base_split)
            families[(i['source'],i['family'])].add(base_split)
            templates[(i['source'],i['template'])].add(base_split)
            canonical[i['canonical_masked_input_sha256']].add(base_split)
            for k in p:
                lengths['positive' if p[k]>0 else 'negative'].append(len(tok.encode(criteria[k],add_special_tokens=False)) if tok else len(criteria[k]))
            options[len(p)] += 1
            longest.append(dict(id=i['record_id'], source=i['source'], split=split, tokens=i['packing']['tokens']))
            omissions[f"{i['policy']}:{'omitted' if i['deliberate_omission'] else 'unmodified'}:{'none' if i['none_target'] else 'positive'}"] += 1
            candidate_coverage[split][i['annotation_support_coverage']] += 1
            parse_count += 1
    assert parse_count==len(index)
    for table in (groups,families,templates,canonical):
        assert all(len(v)==1 for v in table.values())
    assert len(canonical)==len(index), 'duplicate entity-masked full inputs'
    output_files = [dict(path=str(p), bytes=p.stat().st_size, sha256=filehash(p)) for p in sorted(out.glob('*.json*')) if p.name not in {'audit.json','file_hashes.json','reproducibility.json'}]
    write_json(out/'file_hashes.json', output_files)
    result = dict(records=parse_count, unique_questions=len(groups), checks=dict(jsonl_parse=True,
        sdk_all_rows=tok is not None, option_order_target_remapping=tok is not None,
        normalized_input_duplicates=0, conflicting_identical_inputs=0, question_split_overlap=0,
        fact_family_split_overlap=0, heuristic_template_split_overlap=0, source_hashes=verify_sources,
        no_model_load_or_inference=True), candidate_counts=dict(options), target_positions=dict(positions),
        candidate_coverage=dict(candidate_coverage), omission_and_none=dict(omissions),
        option_token_length_means={k:sum(v)/len(v) for k,v in lengths.items()},
        provenance=provenance_checks,
        longest=sorted(longest,key=lambda r:(-r['tokens'],r['id']))[:10])
    write_json(out/'audit.json', result)
    return result


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--data', type=Path, default=DATA)
    p.add_argument('--prior', type=Path, default=PRIOR)
    p.add_argument('--history', type=Path, default=HISTORY)
    p.add_argument('--out', type=Path, default=OUT)
    p.add_argument('--metaqa', type=int, default=9000)
    p.add_argument('--wiki', type=int, default=20000)
    p.add_argument('--audit-only', action='store_true')
    a = p.parse_args()
    if a.audit_only:
        print(dumps(audit(a.out, setup_tokenizer(a.prior,a.out), True)))
    else:
        build(a)


if __name__ == '__main__':
    main()
