"""Gold-free candidate generation, direction/scope, and split contracts."""
import importlib.util
from pathlib import Path
import random
import sys

spec = importlib.util.spec_from_file_location("laya_path_pilot", Path(__file__).resolve().parents[1] / "scripts/laya_path_pilot.py")
pilot = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pilot
spec.loader.exec_module(pilot)


def test_dynamic_schema_and_capsule_scope(tmp_path):
    path = tmp_path / "source.txt"
    path.write_text("Work|created_by|Maker\nWork|released_by|Press\n", encoding="utf8")
    schema = {"created_by": ("work", "person", "creators", "works created by"),
              "released_by": ("work", "press", "publishers", "works published by")}
    kb = pilot.NativeKB(path, schema)
    candidates, work = kb.candidates("Publishers of works created by [Maker]", "Maker")
    wanted = (("created_by", "in"), ("released_by", "out"))
    assert wanted in candidates
    assert work["schema_states"] <= 256 and len(candidates) <= 7
    assert kb.execute("Maker", wanted)[0] == ["Press"]
    assert kb.execute("Maker", wanted, allowed_lines={0})[0] == []
    assert kb.execute("Maker", (("created_by", "out"),))[0] == []


def test_options_shuffle_without_changing_labels():
    options = [(("directed_by", "out"),), (("written_by", "out"),)]
    seen = set()
    for seed in range(10):
        request, mapping = pilot.make_request("Question", options, random.Random(seed))
        seen.add(next(k for k, p in mapping.items() if p == options[0]))
        assert list(request["questions"]["path"]["criteria"]) == list(mapping)
        assert list(mapping.values()).count(None) == 1
        assert "expected" not in request
    assert len(seen) > 1


def test_inverse_repeat_can_reach_coauthors(tmp_path):
    path = tmp_path / "source.txt"
    path.write_text("Work|written_by|Author A\nWork|written_by|Author B\n", encoding="utf8")
    kb = pilot.NativeKB(path, allow_repeated_relations=True)
    plan = (("written_by", "in"), ("written_by", "out"))
    assert plan in kb.candidates("Writers of films written by [Author A]", "Author A")[0]
    assert kb.execute("Author A", plan)[0] == ["Author B"]
