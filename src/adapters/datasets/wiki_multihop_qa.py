from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
from typing import Optional

from logger import get_logger
from src.adapters.datasets.base import DatasetAdapter, DatasetBundle, EvaluationSample
from src.adapters.datasets.hf_disk import load_dataset_split
from src.adapters.datasets.paths import resolve_dataset_root
from src.helpers import Document
from src.adapters.datasets.sampling import stratified_sample


@dataclass(slots=True)
class WikiMultiHopQAConfig:
    root: Path = Path("data/datasets/2WikiMultiHopQA")
    split: str = "train"


class WikiMultiHopQAAdapter(DatasetAdapter):
    """Adapter for the local 2WikiMultiHopQA dataset."""

    def __init__(self, config: WikiMultiHopQAConfig | None = None) -> None:
        self.config = config or WikiMultiHopQAConfig()
        self._logger = get_logger(__name__)

    def load(
        self,
        *,
        limit_documents: Optional[int] = None,
        limit_eval_samples: Optional[int] = None,
    ) -> DatasetBundle:
        root = resolve_dataset_root(self.config.root)
        dataset = load_dataset_split(root, self.config.split)
        document_limit = (
            limit_documents if limit_documents is not None else limit_eval_samples
        )
        # Sample row indices using labels before materializing article text.
        types = dataset["type"]
        indices = stratified_sample(
            list(range(len(dataset))), document_limit, key=lambda i: str(types[i])
        )
        rows_for_documents = dataset.select(indices)
        rows_for_eval = stratified_sample(
            list(rows_for_documents),
            limit_eval_samples,
            key=lambda row: str(row.get("type") or ""),
        )

        documents_by_id = {}
        for row in rows_for_documents:
            context = row.get("context") or {}
            for title, sentences in zip(
                context.get("title") or [], context.get("sentences") or []
            ):
                text = str(title) + "\n" + "\n".join(str(s) for s in sentences)
                identity = hashlib.sha256(text.encode("utf8")).hexdigest()
                documents_by_id[identity] = Document(
                    id="2wiki:article:" + identity,
                    text=text,
                    metadata={
                        "dataset": "2WikiMultiHopQA",
                        "title": str(title),
                        "sentences": list(sentences),
                    },
                )
        documents = list(documents_by_id.values())

        eval_samples = [
            EvaluationSample(
                id=str(row.get("id") or f"2wiki:{self.config.split}:{index}"),
                question=str(row.get("question") or ""),
                answers=[str(row.get("answer") or "")],
                metadata={
                    "dataset": "2WikiMultiHopQA",
                    "type": row.get("type"),
                    "supporting_facts": row.get("supporting_facts") or {},
                    "evidences": row.get("evidences") or [],
                    "supporting_sentences": _supporting_sentences(row),
                    "split": self.config.split,
                },
            )
            for index, row in enumerate(rows_for_eval)
        ]

        self._logger.info(
            "loaded 2WikiMultiHopQA documents=%s eval_samples=%s",
            len(documents),
            len(eval_samples),
        )

        return DatasetBundle(
            name="2WikiMultiHopQA",
            documents=documents,
            eval_samples=eval_samples,
            metadata={"split": self.config.split, "root": str(root)},
        )


def _supporting_sentences(row: dict) -> list[dict]:
    context = row.get("context") or {}
    by_title = dict(zip(context.get("title") or [], context.get("sentences") or []))
    facts = row.get("supporting_facts") or {}
    return [
        {
            "title": str(title),
            "sentence_id": int(index),
            "text": str(by_title[title][int(index)]),
        }
        for title, index in zip(facts.get("title") or [], facts.get("sent_id") or [])
        if title in by_title and 0 <= int(index) < len(by_title[title])
    ]


def _limited(dataset, limit: Optional[int]):
    if limit is None:
        return dataset
    return dataset.select(range(min(limit, len(dataset))))


def _context_to_text(context: dict) -> str:
    titles = context.get("title") or []
    sentences_by_title = context.get("sentences") or []
    sections = []
    for title, sentences in zip(titles, sentences_by_title):
        sections.append(f"{title}\n{' '.join(sentences)}")
    return "\n\n".join(sections)
