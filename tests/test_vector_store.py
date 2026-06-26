from latent_graphrag.adapters.vector_store.faiss_store import FaissVectorStore


def test_faiss_vector_store_persists_and_searches(tmp_path):
    store = FaissVectorStore(tmp_path)
    store.upsert(
        "fixture",
        [[1.0, 0.0], [0.0, 1.0]],
        [{"subgraph_id": "sg_a"}, {"subgraph_id": "sg_b"}],
    )

    reloaded = FaissVectorStore(tmp_path)
    hits = reloaded.search("fixture", [0.9, 0.1], top_k=1)

    assert hits[0]["payload"]["subgraph_id"] == "sg_a"


def test_faiss_vector_store_upsert_replaces_collection(tmp_path):
    store = FaissVectorStore(tmp_path)
    store.upsert(
        "fixture",
        [[1.0, 0.0], [0.0, 1.0]],
        [{"subgraph_id": "sg_a"}, {"subgraph_id": "sg_b"}],
    )
    store.upsert("fixture", [[0.0, 1.0]], [{"subgraph_id": "sg_only"}])

    hits = store.search("fixture", [1.0, 0.0], top_k=5)

    assert [hit["payload"]["subgraph_id"] for hit in hits] == ["sg_only"]
