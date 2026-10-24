"""Public API validation, partial failures, and evidence-only replay behavior."""
from __future__ import annotations

from concurrent.futures import Future
import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from src.adapters.storage.graph_store import GraphEdge, GraphNode
from src.optimized_grag.retrieval.types import EvidencePath
from src.web.app import create_app
from src.web.presentation import present_record
from src.web.service import CATALOG_PATH, StudioService


class InlineExecutor:
    def submit(self, function, *args):
        future = Future()
        try:
            future.set_result(function(*args))
        except Exception as exc:
            future.set_exception(exc)
        return future

    def shutdown(self, **kwargs):
        pass


def make_service(tmp_path: Path):
    path = tmp_path / "studio.json"
    path.write_text(json.dumps({"questions": [], "benchmarks": [{"hop": 2}, {"hop": 3}], "provenance": "Measured"}))
    service = StudioService(path)
    service.executor.shutdown()
    service.executor = InlineExecutor()
    return service


def test_api_contract_and_validation(tmp_path):
    with TestClient(create_app(make_service(tmp_path))) as client:
        assert client.get("/api/health").json()["dataset"] == "MetaQA"
        assert client.get("/api/catalog").json()["provenance"] == "Measured"
        assert client.get("/api/benchmarks?hop=2").json()["benchmarks"] == [{"hop": 2}]
        assert client.get("/api/benchmarks?hop=9").status_code == 422
        assert client.get("/api/runs/missing").status_code == 404
        for payload in [{"question": "  "}, {"question": "hello", "mode": "other"}, {"question": "hello", "scope": "full_graph"}, {"question": "hello", "dataset": "2wiki"}, {"question": "a" * 1201}]:
            assert client.post("/api/runs", json=payload).status_code == 422


def test_research_partial_failure_preserves_successful_result(tmp_path):
    service = make_service(tmp_path)
    calls = []

    class Pipeline:
        config = SimpleNamespace(answer_mode="auto", retrieval_scope="capsules_with_portals")
        instrumentation = SimpleNamespace(metrics=[], counts={}, values={})

        def answer(self, question):
            calls.append((question, self.config.answer_mode, self.config.retrieval_scope))
            nodes = [GraphNode(id="film", properties={"name": "Film"}), GraphNode(id="director", properties={"name": "Director"})]
            edge = GraphEdge(id="fact", source_id="film", target_id="director", type="DIRECTED_BY")
            fact_text = "Film -[DIRECTED_BY]-> Director"
            path = EvidencePath(nodes=nodes, edges=[edge], score=1, text=fact_text)
            context = SimpleNamespace(question=question, evidence_paths=[path], source_snippets=[], selected_capsules=[], context_text=fact_text, seed_node_ids=["film"], details={"query_embedding_skipped": True})
            return SimpleNamespace(answer='{"answers": []}', context=context)

    def pipeline(system):
        if system == "normal_grag":
            raise ConnectionError("Embedding server offline")
        return Pipeline()

    service._pipeline = pipeline
    service.index_seconds["optimized_grag"] = 0
    with TestClient(create_app(service)) as client:
        response = client.post("/api/runs", json={"question": "  who directed [Film]?  ", "mode": "research", "scope": "capsules", "generate": False})
        assert response.status_code == 202
        job = client.get(f"/api/runs/{response.json()['id']}").json()
        assert job["status"] == "complete"
        assert set(job["results"]) == {"optimized_grag"}
        assert "Embedding server offline" in job["errors"]["normal_grag"]
        assert job["results"]["optimized_grag"]["cpu_ms"] >= 0
        assert job["results"]["optimized_grag"]["evidence_count"] == 1
        assert len(job["results"]["optimized_grag"]["graph"]["nodes"]) == 2
        assert calls == [("who directed [Film]?", "symbolic", "capsules")]


def test_replay_answers_cannot_escape_retrieved_facts():
    planner = SimpleNamespace(predict=lambda *_: [([("DIRECTED_BY", "out")], .99)])
    record = {"system": "optimized_grag", "question": "Who directed [Film]?", "seed_node_ids": ["film"], "generated_answer": "", "details": {}, "context_text": "", "evidence_units": [
        {"id": "fact1", "text": "Film -[DIRECTED_BY]-> Director", "metadata": {"triple": ["film", "DIRECTED_BY", "director"]}},
        {"id": "unrelated", "text": "Other film -[DIRECTED_BY]-> Someone else", "metadata": {"triple": ["other", "DIRECTED_BY", "someone_else"]}},
    ]}
    result = present_record(record, planner=planner)
    assert result["answers"] == ["Director"]
    assert result["answer_origin"] == "Reconstructed from saved retrieved facts"
    assert "someone_else" not in {node["id"] for node in result["graph"]["nodes"]}


def test_shipped_replay_has_all_hops_and_valid_graphs():
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    assert {row["hop"] for row in catalog["questions"]} == {1, 2, 3}
    for question in catalog["questions"]:
        assert question["results"]["optimized_grag"]["answers"]
        for result in question["results"].values():
            graph = result["graph"]
            ids = {node["id"] for node in graph["nodes"]}
            assert len(ids) <= 22
            assert len(graph["edges"]) <= 28
            assert all(edge["source"] in ids and edge["target"] in ids for edge in graph["edges"])
            assert result["latency_ms"] >= 0
            assert result["cpu_ms"] is None


def test_job_queue_is_bounded(tmp_path):
    service = make_service(tmp_path)
    service.jobs.update({str(index): {"status": "queued"} for index in range(4)})
    with TestClient(create_app(service)) as client:
        response = client.post("/api/runs", json={"question": "who directed [Film]?"})
        assert response.status_code == 429


def test_chat_uses_same_selected_model_for_both_pipelines_and_redacts_key(tmp_path, monkeypatch):
    from src.web.providers import ChatOutput
    service = make_service(tmp_path)
    model_calls, retrieval_calls = [], []

    class Generator:
        def __init__(self, provider, model, secret):
            model_calls.append((provider, model, secret))
            self.model = model

        def chat(self, messages, *, on_delta, cancelled):
            assert "Retrieved MetaQA evidence" in messages[-1]["content"]
            assert [message["role"] for message in messages] == ["system", "user"]
            assert "Unsupported previous claim" not in json.dumps(messages)
            on_delta("**Director**")
            return ChatOutput("**Director**", {"output_tokens": 2}, 12)

    class Pipeline:
        config = SimpleNamespace(answer_mode="auto", retrieval_scope="capsules_with_portals")
        instrumentation = SimpleNamespace(metrics=[], counts={}, values={})

        def retrieve(self, question):
            retrieval_calls.append(question)
            return SimpleNamespace(question=question, evidence_paths=[], source_snippets=[], selected_capsules=[], context_text="Movie directed by Director.", seed_node_ids=[], details={"query_embedding_skipped": True})

    monkeypatch.setattr("src.web.providers.ChatProvider", Generator)
    service._pipeline = lambda _: Pipeline()
    with TestClient(create_app(service)) as client:
        response = client.post("/api/runs", json={"question": "Who directed [Movie]?", "mode": "research", "provider": "groq", "model": "selected-model", "api_key": "private-key", "history": [{"role": "assistant", "content": "Unsupported previous claim"}]})
        job = client.get(f"/api/runs/{response.json()['id']}").json()
        assert job["status"] == "complete"
        assert set(job["results"]) == {"normal_grag", "optimized_grag"}
        assert retrieval_calls == ["Who directed [Movie]?"] * 2
        assert model_calls == [("groq", "selected-model", "private-key")]
        assert all(result["answer"] == "**Director**" and result["model"] == "selected-model" for result in job["results"].values())
        assert all(result["details"]["answer_prompt_version"] == "metaqa_grounded_markdown_v2" for result in job["results"].values())
        assert job["drafts"]["normal_grag"] == "**Director**"
        assert "private-key" not in json.dumps(job)
        assert "api_key" not in job["request"]
