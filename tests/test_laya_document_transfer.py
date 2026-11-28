"""Gold-free source-bundle policy contracts; no GPU or model needed."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from laya_document_transfer import bundle_indices,source_cue,BundleView


def test_bundles_are_valid_distinct_and_deterministic():
    for size in range(9):
        bundles=bundle_indices(size)
        assert len(bundles)==len(set(bundles))
        assert all(ix and len(set(ix))==len(ix) and min(ix)>=0 and max(ix)<size for ix in bundles)
        assert bundles==bundle_indices(size)
    assert bundle_indices(0)==[]
    assert bundle_indices(1)==[(0,)]
    assert bundle_indices(8)==[(0,1),(0,2,3),(0,4,5),(1,2,3,4)]


def test_cue_is_extractive_bounded_and_question_conditioned():
    class Tokenizer:
        def encode(self,text,**kwargs):return text.split()
        def decode(self,tokens):return ' '.join(tokens)
    snippet=SimpleNamespace(text='Unrelated introduction. Alice was born in London in 1970.',metadata={'title':'Alice biography'})
    cue=source_cue('Where was Alice born?',snippet,Tokenizer(),budget=6)
    assert cue=='Alice biography: Alice was born in London in'
    # No support annotation or answer is required by the extraction policy.
    assert '1970' not in cue


def test_capsule_bundle_rejects_source_outside_selected_membership():
    from dataclasses import dataclass
    import pytest
    @dataclass
    class Config:
        max_context_chars:int=6000
    selected=SimpleNamespace(capsule=SimpleNamespace(nodes=[SimpleNamespace(id='node',properties={'text':'source','source_chunk_id':'allowed'})]))
    delegate=SimpleNamespace(config=Config(),retrieve=lambda q:SimpleNamespace(selected_capsules=[selected]),
        context_builder=SimpleNamespace(rank_source_snippets=lambda **kw:[SimpleNamespace(id='escaped')]))
    with pytest.raises(AssertionError,match='escaped selected source membership'):
        BundleView(delegate,'capsules').retrieve('A question without gold inputs')
