from latent_graphrag.infra.runtime import build_runtime


def test_fixture_query_answers_one_hop_question_with_evidence():
    runtime = build_runtime()
    response = runtime.query_service.ask("Who directed Titanic?", top_k=3)

    assert response.answer.answer == "James Cameron"
    assert response.answer.triples[0].as_tuple() == ("Titanic", "directed_by", "James Cameron")
    assert response.routes


def test_fixture_query_answers_two_hop_question_with_evidence_path():
    runtime = build_runtime()
    response = runtime.query_service.ask("Where was the actor of Titanic born?", top_k=3)

    assert response.answer.answer == "Los Angeles"
    assert [triple.relation for triple in response.answer.triples] == ["starred_actor", "born_in"]
