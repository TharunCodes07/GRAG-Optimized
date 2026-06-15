from latent_graphrag.application.label_service import GoldSubgraphLabelService
from latent_graphrag.core.entities import KnowledgeTriple, QuestionExample, SubgraphRef


def test_gold_label_service_maps_exact_covering_subgraph():
    triple = KnowledgeTriple("Titanic", "directed_by", "James Cameron")
    question = QuestionExample(
        id="q1",
        question="Who directed Titanic?",
        answers=["James Cameron"],
        gold_triples=[triple],
    )
    sg = SubgraphRef(id="sg1", type="fixture", node_ids=["Titanic", "James Cameron"], edge_ids=[triple.edge_id])
    record = GoldSubgraphLabelService().label(question, [sg])
    assert record is not None
    assert record.positive_subgraph_ids == ["sg1"]
