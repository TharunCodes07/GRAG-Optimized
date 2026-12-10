"""Microsoft GraphRAG Local Search bridge (isolated venv).

Serves official Local-Search context assembly for the shared native MetaQA
index on stdin/stdout so the main project environment (which does not have
graphrag installed) can use Microsoft GraphRAG as a baseline system.

One request JSON per line on stdin:
  {"question": "...", "anchored": true, "generate": false, "gen_model": ""}

One result JSON per line on stdout:
  {"ok": true, "context": "...", "context_tokens": N,
   "evidence": {"entities": [...], "relationships": [...], "sources": [...]},
   "retrieval_ms": F, "anchored": bool,
   "answer": "...", "generated": bool, "gen_ms": F|null}
  {"ok": false, "error": "..."}

Context assembly (official LocalSearchMixedContext) is built once at start.
Loading and offline indexing are excluded from retrieval_ms by construction.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "cache" / "microsoft_graphrag"
OLLAMA = "http://127.0.0.1:11434/api"


def api(route, payload):
    request = urllib.request.Request(
        OLLAMA + "/" + route,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


class OllamaEmbedder:
    """Query embedder with Nomic's documented search_query prefix (matches the
    search-stage embedder used when the entity index was built)."""

    def embedding(self, *, input):  # graphrag_vectors duck-typed embedder
        texts = ["search_query: " + t for t in input]
        response = api("embed", dict(model="nomic-embed-text", input=texts, keep_alive="30m"))
        return SimpleNamespace(first_embedding=response["embeddings"][0])


def load_builder():
    import pandas as pd
    from graphrag.config.defaults import graphrag_config_defaults
    from graphrag.data_model.community_report import CommunityReport
    from graphrag.data_model.entity import Entity
    from graphrag.data_model.relationship import Relationship
    from graphrag.data_model.text_unit import TextUnit
    from graphrag.query.structured_search.local_search.mixed_context import (
        LocalSearchMixedContext,
    )
    from graphrag_vectors import VectorStoreDocument
    from graphrag_vectors.lancedb import LanceDBVectorStore

    entities = pd.read_parquet(OUT / "entities.parquet")
    relationships = pd.read_parquet(OUT / "relationships.parquet")
    units = pd.read_parquet(OUT / "text_units.parquet")

    groups = json.loads((OUT / "communities.json").read_text())["groups"]
    missing = [
        g["id"]
        for g in groups
        if not (OUT / "reports" / f"{g['id']}.json").exists()
    ]
    if missing:
        raise RuntimeError(
            f"MS-GraphRAG index has {len(missing)}/{len(groups)} community reports "
            f"missing. Finish report generation (Groq) before querying, e.g. the "
            f"benchmark_microsoft_graphrag.py reports stage. First few: {missing[:5]}"
        )
    membership = defaultdict(list)
    reports = []
    for group in groups:
        for name in group["nodes"]:
            membership[name].append(group["id"])
        report = json.loads((OUT / "reports" / f"{group['id']}.json").read_text())["report"]
        content = (
            report["summary"] + "\n"
            + "\n".join(
                str(f.get("summary", "")) + "\n" + str(f.get("explanation", ""))
                for f in report.get("findings", [])
            )
        )
        reports.append(
            CommunityReport(
                id=group["id"],
                short_id=group["id"],
                title=report["title"],
                community_id=group["id"],
                summary=report["summary"],
                full_content=content,
                rank=float(report.get("rating", 1)),
            )
        )

    entity_models = [
        Entity(
            id=r.id,
            short_id=str(r.human_readable_id),
            title=r.title,
            type=r.type,
            description=r.description,
            text_unit_ids=list(r.text_unit_ids),
            rank=int(r.degree),
            community_ids=membership[r.title],
        )
        for r in entities.itertuples()
    ]
    rel_models = [
        Relationship(
            id=r.id,
            short_id=str(r.human_readable_id),
            source=r.source,
            target=r.target,
            description=r.description,
            weight=float(r.weight),
            rank=int(r.rank),
            text_unit_ids=list(r.text_unit_ids),
        )
        for r in relationships.itertuples()
    ]
    text_models = [
        TextUnit(
            id=r.id,
            short_id=str(r.human_readable_id),
            text=r.text,
            entity_ids=list(r.entity_ids),
            relationship_ids=list(r.relationship_ids),
        )
        for r in units.itertuples()
    ]

    store = LanceDBVectorStore(
        db_uri=str(OUT / "lancedb"), index_name="entity_description", vector_size=768
    )
    store.connect()
    if store.count() != len(entities):
        raise ValueError(f"Incomplete vector store: {store.count()} / {len(entities)}")

    builder = LocalSearchMixedContext(
        entities=entity_models,
        relationships=rel_models,
        text_units=text_models,
        community_reports=reports,
        entity_text_embeddings=store,
        text_embedder=OllamaEmbedder(),
    )
    return builder


def generate(question: str, context: str, model: str, api_key: str) -> tuple[str, float]:
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Answer the question using only the provided evidence. If the "
                    "evidence does not contain the answer, say exactly: INSUFFICIENT "
                    "CONTEXT. Keep the answer to a short list of entity names, one "
                    "per line, when the question asks for a set."
                ),
            },
            {"role": "user", "content": f"EVIDENCE:\n{context}\n\nQUESTION:\n{question}"},
        ],
        "max_completion_tokens": 256,
        "temperature": 0.0,
    }
    request = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    started = time.perf_counter()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                result = json.load(response)
            answer = result["choices"][0]["message"]["content"].strip()
            return answer, 1000 * (time.perf_counter() - started)
        except Exception as exc:  # noqa: BLE001 - bridge isolates all API errors
            if attempt == 3:
                return f"GENERATION FAILED: {exc}", 1000 * (time.perf_counter() - started)
            time.sleep(2 ** attempt)
    return "", 0.0


def main():
    import sys as _sys
    _sys.path.insert(0, str(ROOT))
    builder = load_builder()
    # Official Local Search defaults (see docs/microsoft_graphrag_protocol.md).
    from graphrag.config.defaults import graphrag_config_defaults

    # Fact-index map for normalized graph-edge evidence (see bridge payload).
    # The BYOG export writes description as "<source> <type> <target>.", so the
    # type is the middle slice (source/target names may contain repeated words).
    import pandas as _pd

    _rel = _pd.read_parquet(OUT / "relationships.parquet")
    _FACT_MAP = {}
    for _r in _rel.itertuples():
        _mid = _r.description[len(_r.source):len(_r.description) - len(_r.target) - 1]
        _FACT_MAP[int(_r.human_readable_id)] = {
            "source": _r.source,
            "target": _r.target,
            "type": _mid.strip().upper().replace(" ", "_"),
            "text": _r.description,
        }
    _ENTITY_NAMES = {int(r.human_readable_id): r.title for r in _pd.read_parquet(OUT / "entities.parquet").itertuples()}

    defaults = graphrag_config_defaults.local_search
    params = {
        "max_context_tokens": defaults.max_context_tokens,
        "text_unit_prop": defaults.text_unit_prop,
        "community_prop": defaults.community_prop,
        "top_k_mapped_entities": defaults.top_k_entities,
        "top_k_relationships": defaults.top_k_relationships,
    }
    groq_key = (OUT / "groq_api_key.txt").read_text().strip() if (OUT / "groq_api_key.txt").exists() else ""
    print(json.dumps({"ok": True, "ready": True, "scope": "msgraphrag-bridge-v1"}), flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            question = str(req["question"])
            anchored = bool(req.get("anchored", False))
            included = (
                re.findall(r"\[([^\]]+)\]", question)
                if anchored
                else (req.get("anchor_names") or [])
            )
            started = time.perf_counter()
            result = builder.build_context(question, include_entity_names=included, **params)
            retrieval_ms = 1000 * (time.perf_counter() - started)
            context = (
                result.context_chunks
                if isinstance(result.context_chunks, str)
                else "\n".join(result.context_chunks)
            )
            evidence = {}
            for key, frame in result.context_records.items():
                if frame is not None and not frame.empty:
                    evidence[key] = [str(v) for v in frame["id"]]
            # Delivered source facts with normalized triple parts, for the
            # main-env client to build graph-edge evidence units.
            fact_rows = []
            for rid in map(int, evidence.get("sources", [])):
                if rid in _FACT_MAP:
                    fact = _FACT_MAP[rid]
                    fact_rows.append({
                        "id": rid,
                        "subject": fact["source"],
                        "object": fact["target"],
                        "relation": fact["type"],
                        "text": fact["text"],
                    })
            record = {
                "ok": True,
                "question": question,
                "anchored": bool(included),
                "context": context,
                "context_tokens": builder.tokenizer.num_tokens(context),
                "evidence": evidence,
                "facts": fact_rows,
                "entity_names": {
                    i: _ENTITY_NAMES[int(i)]
                    for i in evidence.get("entities", [])
                    if i in _ENTITY_NAMES
                },
                "retrieval_ms": retrieval_ms,
                "returned_rows": {k: len(v) for k, v in result.context_records.items()},
            }
            if req.get("generate"):
                model = req.get("gen_model") or "gpt-oss-20b"
                if not groq_key:
                    record["error"] = "No Groq key for generation"
                else:
                    answer, gen_ms = generate(question, context, model, groq_key)
                    record["answer"] = answer
                    record["generated"] = "FAILED" not in answer
                    record["gen_ms"] = gen_ms
            print(json.dumps(record), flush=True)
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"[:400]}), flush=True)


if __name__ == "__main__":
    main()
