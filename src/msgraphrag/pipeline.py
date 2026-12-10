"""Microsoft GraphRAG (official Local Search) as a baseline system.

Runs the official ``graphrag`` Local-Search context assembly inside the
isolated ``.venv-msgraphrag`` via ``scripts/msgraphrag_bridge.py`` and
adapts its output to the shared pipeline contract (``retrieve`` / ``answer``).
The shared native index (BYOG export, Leiden communities, Nomic entity
embeddings, community reports) is documented in
``docs/microsoft_graphrag_protocol.md``.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class MicrosoftGraphRAGConfig:
    """No per-request knobs: official Local Search defaults are fixed.

    See docs/microsoft_graphrag_protocol.md for the locked configuration and
    the recorded departures (Gemini->Groq report model, 600-word reports).
    """

    anchored: bool = False
    generate: bool = False
    gen_model: str = "openai/gpt-oss-20b"
    gen_provider: str = "groq"


class _Bridge:
    """Long-lived bridge subprocess; the heavy index loads once, per process."""

    def __init__(self) -> None:
        self._proc: Optional[subprocess.Popen] = None

    @property
    def proc(self) -> subprocess.Popen:
        if self._proc is None or self._proc.poll() is not None:
            venv_python = ROOT / ".venv-msgraphrag" / "Scripts" / "python.exe"
            self._proc = subprocess.Popen(
                [str(venv_python), str(ROOT / "scripts" / "msgraphrag_bridge.py")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=str(ROOT),
            )
            line = self._proc.stdout.readline()
            ready = json.loads(line)
            if not ready.get("ok"):
                raise RuntimeError(f"MS-GraphRAG bridge failed to start: {ready}")
        return self._proc

    def close(self) -> None:
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.stdin.write(json.dumps({"close": True}).encode() + b"\n")
            proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


class _Context:
    """Adapter context for the shared evaluation runner's generic path."""

    def __init__(self, context_text: str, details: dict[str, Any]) -> None:
        self.context_text = context_text
        self.details = details


class _MSResult:
    """Lightweight evidence unit the shared runner's generic path understands."""

    def __init__(self, text: str, source: str, score: float, metadata: dict[str, Any], rid: str) -> None:
        self.text = text
        self.source = source
        self.score = score
        self.metadata = metadata
        self.id = rid


@dataclass
class MicrosoftRetrievedContext:
    question: str
    context_text: str
    context_tokens: int
    anchored: bool
    retrieval_ms: float
    evidence: dict[str, list[str]]
    facts: list[dict[str, Any]] = field(default_factory=list)
    entity_names: dict[str, str] = field(default_factory=dict)
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def results(self) -> list[_MSResult]:
        # Expose delivered facts as graph-edge evidence units. The MetaQA
        # scorer normalizes subject/object/relation via its own _entity_id /
        # _relation_id; the raw fact text is the substring that survives the
        # runner's "only count rendered evidence" filter.
        units: list[_MSResult] = []
        for fact in self.facts:
            rid = str(fact.get("id", ""))
            units.append(
                _MSResult(
                    text=str(fact.get("text", "")),
                    source="graph_edge",
                    score=1.0,
                    metadata={
                        "subject": fact.get("subject"),
                        "object": fact.get("object"),
                        "relation": fact.get("relation"),
                        "id": rid,
                    },
                    rid=rid,
                )
            )
        return units


@dataclass
class MicrosoftGraphRAGAnswer:
    question: str
    context_text: str
    answer: str
    generated: bool
    retrieval_ms: float
    generation_ms: Optional[float] = None


class MicrosoftGraphRAG:
    """Official Microsoft GraphRAG Local Search baseline for the harness/UI."""

    def __init__(self, config: Optional[MicrosoftGraphRAGConfig] = None) -> None:
        self.config = config or MicrosoftGraphRAGConfig()
        self._bridge = _Bridge()

    def index_dataset_bundle(self, bundle, include_documents: bool = False) -> dict:
        """The shared native index is pre-built (BYOG); nothing to index here."""
        return {
            "scope": "prebuilt native MS-GraphRAG index",
            "protocol": "docs/microsoft_graphrag_protocol.md",
            "indexed_documents": 0,
            "note": "Offline indexing is reported separately; see the protocol doc.",
        }

    def _query(self, question: str, *, anchored: bool, generate: bool) -> dict:
        proc = self._bridge.proc
        request = {
            "question": question,
            "anchored": anchored,
            "generate": generate,
            "gen_model": self.config.gen_model,
            "gen_provider": self.config.gen_provider,
        }
        proc.stdin.write(json.dumps(request).encode() + b"\n")
        proc.stdin.flush()
        result = json.loads(proc.stdout.readline())
        if not result.get("ok"):
            raise RuntimeError(f"MS-GraphRAG bridge error: {result.get('error')}")
        return result

    def retrieve(self, question: str) -> MicrosoftRetrievedContext:
        started = time.perf_counter()
        result = self._query(
            question,
            anchored=self.config.anchored,
            generate=self.config.generate,
        )
        latency = (time.perf_counter() - started) / 1000.0
        return MicrosoftRetrievedContext(
            question=question,
            context_text=result["context"],
            context_tokens=int(result.get("context_tokens", 0)),
            anchored=bool(result.get("anchored")),
            retrieval_ms=float(result.get("retrieval_ms", 0.0)),
            evidence=result.get("evidence", {}),
            facts=result.get("facts", []),
            entity_names=result.get("entity_names", {}),
            details={
                "scope": "official MS Local Search; indexing and LLM excluded",
                "retrieval_ms_in_bridge": result.get("retrieval_ms"),
                "context_tokens": result.get("context_tokens"),
                "returned_rows": result.get("returned_rows", {}),
                "latency_includes": "subprocess IPC + fresh Ollama query embedding "
                "+ LanceDB entity match + official context assembly",
            },
        )

    def answer(self, question: str) -> MicrosoftGraphRAGAnswer:
        started = time.perf_counter()
        result = self._query(question, anchored=self.config.anchored, generate=True)
        latency = (time.perf_counter() - started) / 1000.0
        return MicrosoftGraphRAGAnswer(
            question=question,
            context_text=result["context"],
            answer=result.get("answer", ""),
            generated=bool(result.get("generated", False)),
            retrieval_ms=float(result.get("retrieval_ms", 0.0)),
            generation_ms=result.get("gen_ms"),
            details={
                "gen_provider": self.config.gen_provider,
                "gen_model": self.config.gen_model,
                "end_to_end_ms": latency * 1000,
            },
        )
