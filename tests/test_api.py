from fastapi.testclient import TestClient

from latent_graphrag.api.main import create_app
from latent_graphrag.infra.runtime import build_runtime


def test_query_endpoint_returns_grounded_answer():
    client = TestClient(create_app(build_runtime()))
    response = client.post("/api/v1/query", json={"question": "Who directed Titanic?", "top_k": 3})

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "James Cameron"
    assert payload["evidence"] == [["Titanic", "directed_by", "James Cameron"]]
    assert payload["subgraphs"]


def test_health_endpoint_reports_loaded_runtime():
    client = TestClient(create_app(build_runtime()))
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
