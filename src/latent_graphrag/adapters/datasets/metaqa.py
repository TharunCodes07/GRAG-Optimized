from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from latent_graphrag.core.entities import KnowledgeTriple, QuestionExample
from latent_graphrag.support.hashing import stable_hash


class MetaQADatasetAdapter:
    name = "metaqa"
    version = "v1"

    """Minimal MetaQA adapter skeleton.

    Expected raw files vary by download mirror. Keep parsing isolated here so
    the rest of the product never depends on MetaQA file quirks.
    """

    def __init__(
        self,
        root: str | Path,
        component: str = "vanilla",
        hop_counts: list[int] | None = None,
        max_questions_per_split: int | None = None,
    ) -> None:
        self.root = Path(root)
        self.component = component
        self.hop_counts = hop_counts or [1, 2, 3]
        self.max_questions_per_split = max_questions_per_split

    def triples(self) -> Iterable[KnowledgeTriple]:
        kb_path = self._kb_path()
        if kb_path is None:
            return []
        with kb_path.open("r", encoding="utf-8") as f:
            for idx, line in enumerate(f, start=1):
                raw = line.strip()
                if not raw:
                    continue
                separator = "|" if "|" in raw else "\t"
                parts = [p.strip() for p in raw.split(separator)]
                if len(parts) != 3:
                    continue
                yield KnowledgeTriple(
                    parts[0],
                    parts[1],
                    parts[2],
                    {"source_dataset": "metaqa", "source_path": str(kb_path), "line_number": idx},
                )

    def questions(self, split: str) -> Iterable[QuestionExample]:
        files = self._question_files(split)
        examples: list[QuestionExample] = []
        for path in files:
            hop_count = self._infer_hop_count(path)
            with path.open("r", encoding="utf-8") as f:
                for idx, line in enumerate(f, start=1):
                    parsed = self._parse_question_line(line.strip())
                    if parsed is None:
                        continue
                    question, answers, topics = parsed
                    clean_split = split if split != "all" else self._infer_split(path)
                    file_id = stable_hash(str(path.relative_to(self.root)) if path.is_relative_to(self.root) else str(path), 8)
                    examples.append(
                        QuestionExample(
                            id=f"metaqa_{clean_split}_{hop_count}hop_{self.component}_{file_id}_{idx}",
                            question=question,
                            answers=answers,
                            topic_entities=topics,
                            program={
                                "dataset": "metaqa",
                                "component": self.component,
                                "hop_count": hop_count,
                                "source_path": str(path),
                                "line": idx,
                            },
                            split=clean_split,
                        )
                    )
                    if self.max_questions_per_split and len(examples) >= self.max_questions_per_split:
                        return examples
        return examples

    def _kb_path(self) -> Path | None:
        direct = self.root / "kb.txt"
        if direct.exists():
            return direct
        candidates = sorted(self.root.glob("**/kb.txt"))
        return candidates[0] if candidates else None

    def _question_files(self, split: str) -> list[Path]:
        if not self.root.exists():
            return []

        splits = ["train", "dev", "valid", "val", "test"] if split == "all" else [split]
        files: list[Path] = []
        for split_name in splits:
            for hop in self.hop_counts:
                files.extend(self.root.glob(f"**/{hop}-hop/{self.component}/qa_{split_name}.txt"))
        return sorted(set(files), key=lambda path: (self._infer_hop_count(path) or 0, str(path)))

    def _parse_question_line(self, line: str) -> tuple[str, list[str], list[str]] | None:
        if not line or "\t" not in line:
            return None
        raw_question, raw_answers = line.split("\t", 1)
        topics = [match.strip() for match in re.findall(r"\[([^\]]+)\]", raw_question)]
        question = re.sub(r"\[([^\]]+)\]", r"\1", raw_question).strip()
        answers = [part.strip() for part in re.split(r"\|", raw_answers) if part.strip()]
        if not question or not answers:
            return None
        return question, answers, topics

    def _infer_hop_count(self, path: Path) -> int | None:
        for part in path.parts:
            match = re.search(r"([123])[-_]?hop", part.lower())
            if match:
                return int(match.group(1))
        return None

    def _infer_split(self, path: Path) -> str:
        name = path.name.lower()
        for split in ("train", "dev", "valid", "val", "test"):
            if split in name:
                return "valid" if split == "val" else split
        return "train"
