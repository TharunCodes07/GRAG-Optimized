"""Focused construction checks; no model, retrieval benchmark or QA inference."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1]/'scripts/build_combined_planner_dataset.py'
spec = importlib.util.spec_from_file_location('combined', SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_fact_identity_and_inverse_repeat(tmp_path):
    p = tmp_path/'facts.txt'
    p.write_text('Film A|actor|Person\nFilm B|actor|Person\nFilm B|director|Person\n',encoding='utf8')
    kb = m.KB(p)
    proof = kb.execute('Film A',[('actor','out'),('actor','in')])
    assert proof == {'Film B':(0,1)}
    # Return to the starting entity through DISTINCT facts is valid.
    assert kb.execute('Person',[('actor','in'),('director','out')]) == {'Person':(1,2)}


def test_normalized_quote_span_preserves_unicode_offsets():
    body = 'A straße. Here is the quoted fact, in full! End.'
    a,b = m.find_normalized_span(body,'Here is the quoted fact in full')
    assert body[a:b]=='Here is the quoted fact, in full'


def test_joint_quote_coverage_and_missing_word():
    origin = dict(url='source',published_at='2023-01-01',body_span=[0,25])
    s = m.unit('Article','First fact. Second fact.',origin)
    a = m.unit('Article','First fact.',dict(origin,body_span=[0,11]))
    b = m.unit('Article','Second fact.',dict(origin,body_span=[12,24]))
    assert m.coverage([a,b],[s])=={s['key']}
    assert not m.coverage([a],[s])


def test_support_needs_matching_article_and_event():
    a = m.unit('Person A','He was born in 1960.',dict(url='a',published_at='2020'))
    b = m.unit('Person B','He was born in 1960.',dict(url='b',published_at='2020'))
    c = m.unit('Person A','He was born in 1960.',dict(url='a',published_at='2021'))
    assert not m.coverage([b,c],[a])
    assert m.coverage([a],[a])=={a['key']}
    assert m.date_identity('2023-09-28 12:00:00')==m.date_identity('2023-09-28T12:00:00+00:00')


def test_question_only_candidates_do_not_depend_on_gold():
    pool = [m.unit('Article '+str(i),f'Some full sentence about question topic {i}.',{}) for i in range(20)]
    row = dict(question='question topic',pool=pool,support=[],id='a',source='2wiki')
    first = m.bundles_for(row,'question_only')
    row.update(support=pool[:7],answers=['changed'],category='changed')
    assert first == m.bundles_for(row,'question_only')


def test_multiple_positives_and_omission_are_remapped():
    pool = [m.unit('Article '+str(i),f'Full unique supporting sentence number {i}.',{}) for i in range(12)]
    row = dict(id='q',source='2wiki',question='Which thing?',support=pool[:2],pool=pool,
               category='comparison',template='which entity',family='a',split='train')
    candidates = m.bundles_for(row,'oracle_complete')
    r, i = m.render(row,candidates,'oracle_complete')
    assert len(i['valid_labels'])==2
    assert sum(r['gold']['evidence']['probabilities'].values())==1
    o, oi = m.render(row,candidates,'oracle_complete',omit=True)
    assert oi['none_target'] and oi['deliberate_omission']
    assert all(oi['option_map'][k] is None for k in oi['valid_labels'])
    assert m.render(row,candidates,'oracle_complete')==(r,i)


def test_template_and_composition_assignment():
    assert m.split_for('metaqa','any',[('starred_actors','in'),('directed_by','out')])=='composition_holdout'
    assert m.split_for('metaqa','any',[('has_tags','out')])=='schema_holdout'
    assert m.masked('Who directed [Movie A]?')==m.masked('Who directed [Movie B]?')
