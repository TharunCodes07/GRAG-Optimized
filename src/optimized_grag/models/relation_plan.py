"""Fast learned query-to-directed-relation plan; inference uses NumPy only.

Labels come exclusively from training questions. Retrieval receives question
text, never benchmark hop/type annotations. Unknown or low-confidence plans
fall back to the normal bounded search.
"""

from __future__ import annotations
import json
import re
from pathlib import Path
import numpy as np


def masked_question(text: str) -> str:
    return re.sub(r"\[[^\]]+\]", " entityseed ", text.casefold())


class RelationPlanModel:
    def __init__(self, artifact: str | Path):
        path = Path(artifact)
        self.metadata = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
        self.vocabulary = self.metadata["vocabulary"]
        self.classes = self.metadata["classes"]
        # The artifact owns its ontology; the runtime accepts any relation names.
        mapping = self.metadata.get("class_plans", {})
        self.plans = []
        for label in self.classes:
            plan = mapping.get(label)
            if not plan or any(
                len(step) != 2
                or not isinstance(step[0], str)
                or not step[0]
                or step[1] not in {"in", "out"}
                for step in plan
            ):
                raise ValueError(f"Missing or invalid directed plan for {label!r}")
            self.plans.append([tuple(step) for step in plan])
        with np.load(path.with_suffix(".npz")) as payload:
            self.weights = payload["weights"]
            self.bias = payload["bias"]
            self.idf = payload["idf"]

    def predict(
        self, question: str, top_k: int = 2
    ) -> list[tuple[list[tuple[str, str]], float]]:
        words = re.findall(r"\b\w\w+\b", masked_question(question))
        counts = {}
        for size in (1, 2, 3):
            for i in range(len(words) - size + 1):
                index = self.vocabulary.get(" ".join(words[i : i + size]))
                if index is not None:
                    counts[index] = counts.get(index, 0) + 1
        if not counts:
            return []
        indices = np.fromiter(counts, dtype=np.int64)
        values = np.asarray(list(counts.values()), dtype=np.float32) * self.idf[indices]
        values /= max(float(np.linalg.norm(values)), 1e-12)
        logits = self.weights[:, indices] @ values + self.bias
        # SGD log-loss is one-vs-rest: match sklearn's normalized sigmoid.
        probabilities = 1 / (1 + np.exp(-np.clip(logits, -50, 50)))
        probabilities /= max(float(probabilities.sum()), 1e-12)
        ranked = np.argsort(-probabilities, kind="stable")[:top_k]
        return [(list(self.plans[i]), float(probabilities[i])) for i in ranked]
