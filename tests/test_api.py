from fastapi.testclient import TestClient

from latent_graphrag.api.main import create_app
from latent_graphrag.infra.runtime import build_runtime


def test_query_endpoint_returns_grounded_answer():
    client = TestClient(create_app(build_runtime()))
    response = client.post(
        "/api/v1/query",
        json={"question": "Who directed Titanic?", "top_k": 3},
        headers={"x-request-id": "req_test"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "James Cameron"
    assert payload["evidence"] == [["Titanic", "directed_by", "James Cameron"]]
    assert payload["subgraphs"]
    assert response.headers["x-request-id"] == "req_test"
    assert payload["debug"]["request_id"] == "req_test"


def test_health_endpoint_reports_loaded_runtime():
    client = TestClient(create_app(build_runtime()))
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_metrics_endpoint_reports_query_count():
    client = TestClient(create_app(build_runtime()))
    client.post("/api/v1/query", json={"question": "Who directed Titanic?", "top_k": 3})
    response = client.get("/api/v1/metrics")

    assert response.status_code == 200
    assert "graphrag_query_total 1" in response.text
