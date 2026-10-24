from src.web.prompts import answer_messages, generation_facts


def test_generation_retains_low_ranked_short_film_without_scores_or_unretrieved_facts():
    record = {
        "context_text": "Ranked graph evidence: score=0.7797 Doodlebug. Unrendered distractor.",
        "evidence_units": [
            {"text": "Inception -[DIRECTED_BY]-> Christopher Nolan", "score": .99,
             "metadata": {"triple": ["inception", "DIRECTED_BY", "christopher_nolan"]}},
            {"text": "Doodlebug -[DIRECTED_BY]-> Christopher Nolan", "score": .05,
             "metadata": {"triple": ["doodlebug", "DIRECTED_BY", "christopher_nolan"]}},
        ],
    }
    facts = generation_facts(record)
    assert "Doodlebug -[DIRECTED_BY]-> Christopher Nolan" in facts
    assert "Inception -[DIRECTED_BY]-> Christopher Nolan" in facts
    assert "score=" not in facts and "0.05" not in facts and "0.7797" not in facts
    assert "Unrendered distractor" not in facts


def test_generation_deduplicates_fact_aliases_without_dropping_other_titles():
    record = {"evidence_units": [
        {"text": "film directed by person", "metadata": {"triple": ["film", "DIRECTED_BY", "person"], "subject": "Film", "object": "Person"}},
        {"text": "Film -[DIRECTED_BY]-> Person", "metadata": {"triple": ["film", "DIRECTED_BY", "person"]}},
        {"text": "Another Film -[DIRECTED_BY]-> Person", "metadata": {"triple": ["another", "DIRECTED_BY", "person"]}},
    ]}
    facts = generation_facts(record)
    assert len(facts.splitlines()) == 2
    assert facts.splitlines()[0] == "F001: Film -[DIRECTED_BY]-> Person"
    assert "Another Film" in facts


def test_compound_question_keeps_both_parts_and_empty_context_is_explicit():
    question = "Who directed Titanic and what did Nolan direct?"
    resolved = "Who directed [Titanic], and which films did [Christopher Nolan] direct?"
    facts = generation_facts({})
    messages = answer_messages(question, resolved, facts)
    assert [message["role"] for message in messages] == ["system", "user"]
    assert question in messages[-1]["content"]
    assert resolved in messages[-1]["content"]
    assert "(No evidence retrieved.)" in messages[-1]["content"]


def test_text_only_adapter_fallback_uses_only_its_retrieved_text():
    assert generation_facts({"context_text": "Movie was directed by Person."}) == "Movie was directed by Person."
