from __future__ import annotations

import argparse
import json
from collections import Counter

from latent_graphrag.cli.common import load_yaml
from latent_graphrag.infra.provider_factory import build_default_factory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Show dataset conversion statistics.")
    parser.add_argument("--config", default="configs/experiments_metaqa_mvp.yaml")
    args = parser.parse_args(argv)

    config = load_yaml(args.config)
    dataset = build_default_factory().create("dataset", config.get("dataset", {"provider": "fixture"}))
    triples = list(dataset.triples())
    questions = []
    for split in ("train", "dev", "valid", "test"):
        questions.extend(dataset.questions(split))
    if not questions:
        questions.extend(dataset.questions("all"))

    stats = {
        "dataset": dataset.name,
        "version": dataset.version,
        "triple_count": len(triples),
        "entity_count": len({value for triple in triples for value in (triple.subject, triple.object)}),
        "relation_count": len({triple.relation for triple in triples}),
        "question_count": len(questions),
        "questions_by_split": Counter(question.split for question in questions),
        "questions_with_topic_entity": sum(1 for question in questions if question.topic_entities),
        "questions_with_gold_triples": sum(1 for question in questions if question.gold_triples),
    }
    print(json.dumps(stats, indent=2, sort_keys=True, default=dict))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
