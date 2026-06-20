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
