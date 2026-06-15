from __future__ import annotations

from pathlib import Path
from typing import Iterable

from latent_graphrag.core.entities import KnowledgeTriple, QuestionExample


class MetaQADatasetAdapter:
    name = "metaqa"
    version = "v1"

    """Minimal MetaQA adapter skeleton.

    Expected raw files vary by download mirror. Keep parsing isolated here so
    the rest of the product never depends on MetaQA file quirks.
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def triples(self) -> Iterable[KnowledgeTriple]:
        kb_path = self.root / "kb.txt"
        if not kb_path.exists():
            return []
        with kb_path.open("r", encoding="utf-8") as f:
            for line in f:
                parts = [p.strip() for p in line.strip().split("|")]
                if len(parts) != 3:
                    continue
                yield KnowledgeTriple(parts[0], parts[1], parts[2], {"source_dataset": "metaqa"})

    def questions(self, split: str) -> Iterable[QuestionExample]:
        # Implement once raw folder structure is downloaded.
        # Normalize all variants into QuestionExample.
        return []
