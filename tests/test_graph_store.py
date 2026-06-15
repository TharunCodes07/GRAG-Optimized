from latent_graphrag.adapters.datasets.fixture import TinyFixtureDatasetAdapter
from latent_graphrag.adapters.graph_stores.networkx_store import NetworkXGraphStore


def test_networkx_store_k_hop_and_paths():
    dataset = TinyFixtureDatasetAdapter()
    store = NetworkXGraphStore("fixture")
    store.upsert_triples(dataset.triples())

    ego = store.k_hop("Titanic", hops=2)
    assert "Titanic::starred_actor::Leonardo DiCaprio" in ego.ref.edge_ids
    assert "Leonardo DiCaprio::born_in::Los Angeles" in ego.ref.edge_ids

    paths = store.find_paths("Titanic", "Los Angeles", max_hops=3)
    assert paths
    assert [triple.relation for triple in paths[0]] == ["starred_actor", "born_in"]
