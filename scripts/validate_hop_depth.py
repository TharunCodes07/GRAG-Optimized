"""Byte parity with native Microsoft public context assembly on real KB cases."""
from copy import deepcopy
import json

from benchmark_hop_depth import OUT, dump, expand, expanded_context, setup_ms
from src.adapters.datasets.metaqa import _entity_id
import re


def main():
    builder, by_name, incident, adjacency, _facts, _cls = setup_ms()
    samples = json.loads((OUT / 'samples.json').read_text())
    cases = [next(r for r in samples if r['hop'] == h) for h in (1,2,3)]
    initial = {r.id: deepcopy(r.attributes) for r in builder.relationships.values()}
    checks = []
    for case in cases:
        seed = builder.entities[_entity_id(re.search(r'\[([^]]+)\]', case['question']).group(1))].title
        for depth in (1,2,3):
            selected, _stats = expand(seed, depth, by_name, incident, adjacency)
            # Keep native parity checks small; full candidate expansion remains
            # uncapped in the actual benchmark. Include real overlapping sources.
            selected = [e for e in selected if len(incident[e.title]) <=64][:5]
            for budget in (1000,32000):
                for r in builder.relationships.values():
                    r.attributes = deepcopy(initial[r.id])
                native = builder.build_context('', include_entity_names=[e.title for e in selected], top_k_mapped_entities=0, max_context_tokens=budget, text_unit_prop=.5, community_prop=.1, top_k_relationships=10)
                for r in builder.relationships.values():
                    r.attributes = deepcopy(initial[r.id])
                text, frames = expanded_context(builder, selected, incident, budget)
                assert native.context_chunks == text, (case['id'],depth,budget,'context mismatch')
                assert native.context_records.keys() == frames.keys()
                for key in frames:
                    assert native.context_records[key].equals(frames[key]), (case['id'],depth,budget,key)
                checks.append(dict(id=case['id'],depth=depth,budget=budget,selected=len(selected)))
    dump(OUT / 'upstream_parity.json', dict(passed=True,checks=checks,scope='18 real-KB public-builder comparisons; selected entity sets capped only for parity tests, never for benchmark'))
    print(json.dumps(dict(passed=True,n=len(checks))))


if __name__ == '__main__':
    main()
