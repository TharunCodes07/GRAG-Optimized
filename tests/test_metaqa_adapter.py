from latent_graphrag.adapters.datasets.metaqa import MetaQADatasetAdapter


def test_metaqa_adapter_parses_kb_and_questions(tmp_path):
    root = tmp_path / "metaqa"
    qa_dir = root / "1-hop" / "vanilla"
    qa_dir.mkdir(parents=True)
    (root / "kb.txt").write_text("Titanic|directed_by|James Cameron\n", encoding="utf-8")
    (qa_dir / "qa_train.txt").write_text("Who directed [Titanic]?\tJames Cameron\n", encoding="utf-8")

    adapter = MetaQADatasetAdapter(root)
    triples = list(adapter.triples())
    questions = list(adapter.questions("train"))

    assert triples[0].as_tuple() == ("Titanic", "directed_by", "James Cameron")
    assert questions[0].question == "Who directed Titanic?"
    assert questions[0].topic_entities == ["Titanic"]
    assert questions[0].answers == ["James Cameron"]
    assert questions[0].program["hop_count"] == 1
