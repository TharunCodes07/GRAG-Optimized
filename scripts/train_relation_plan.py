"""Train a cheap directed-relation classifier on stratified MetaQA train data."""

from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from src.adapters.datasets import get_dataset_adapter
from src.adapters.datasets.metaqa_schema import directed_relations
from src.optimized_grag.models.relation_plan import masked_question, RelationPlanModel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-per-hop", type=int, default=10000)
    parser.add_argument("--dev-per-hop", type=int, default=1000)
    parser.add_argument("--output", default="artifacts/models/relation_plan_v6.npz")
    args = parser.parse_args()
    train, dev = [], []
    for hop in (1, 2, 3):
        for split, limit, destination in [
            ("train", args.train_per_hop, train),
            ("dev", args.dev_per_hop, dev),
        ]:
            destination.extend(
                get_dataset_adapter(
                    "metaqa", hop=f"{hop}-hop", variant="vanilla", split=split
                )
                .load(limit_documents=1, limit_eval_samples=limit)
                .eval_samples
            )
    texts = [masked_question(s.question) for s in train]
    labels = [s.metadata["question_type"] for s in train]
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 3), max_features=20000, dtype=np.float32
    )
    x = vectorizer.fit_transform(texts)
    model = SGDClassifier(
        loss="log_loss", alpha=1e-5, max_iter=150, tol=1e-5, random_state=42
    )
    model.fit(x, labels)
    dev_x = vectorizer.transform([masked_question(s.question) for s in dev])
    predictions = model.predict(dev_x)
    gold = np.asarray([s.metadata["question_type"] for s in dev])
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output,
        weights=model.coef_.astype("float32"),
        bias=model.intercept_.astype("float32"),
        idf=vectorizer.idf_.astype("float32"),
    )
    metadata = {
        "schema": 6,
        "model": "tfidf_ngram_logistic_relation_plan",
        "seed": 42,
        "classes": model.classes_.tolist(),
        "class_plans": {label: directed_relations(label) for label in model.classes_},
        "vocabulary": {k: int(v) for k, v in vectorizer.vocabulary_.items()},
        "training_questions": len(train),
        "dev_questions": len(dev),
        "training_sample_ids": [s.id for s in train],
        "training_question_hash": hashlib.sha256("\n".join(texts).encode()).hexdigest(),
        "dev_accuracy": float(np.mean(predictions == gold)),
        "dev_accuracy_by_hop": {
            f"{h}-hop": float(
                np.mean(
                    [
                        p == g
                        for s, p, g in zip(dev, predictions, gold)
                        if s.metadata["hop"] == f"{h}-hop"
                    ]
                )
            )
            for h in (1, 2, 3)
        },
        "runtime_inputs": "question text only; bracket contents masked",
        "sampling": "proportional stratification over complete official splits",
    }
    output.with_suffix(".json").write_text(
        json.dumps(metadata, indent=2), encoding="utf8"
    )
    runtime = RelationPlanModel(output)
    checks = []
    for index in range(min(100, len(dev))):
        actual = runtime.predict(dev[index].question, 1)[0][1]
        expected = float(model.predict_proba(dev_x[index])[0].max())
        checks.append(abs(actual - expected))
    if max(checks, default=0) > 1e-4:
        raise RuntimeError("Exported inference differs from trained classifier")
    print(
        json.dumps(
            {
                k: v
                for k, v in metadata.items()
                if k not in {"vocabulary", "training_sample_ids", "classes"}
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
