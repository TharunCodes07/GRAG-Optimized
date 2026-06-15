from latent_graphrag.adapters.datasets.fixture import TinyFixtureDatasetAdapter
from latent_graphrag.adapters.graph_stores.networkx_store import NetworkXGraphStore
from latent_graphrag.adapters.partitioners.k_hop_ego import KHopEgoPartitioner
from latent_graphrag.adapters.partitioners.relation_slice import RelationSlicePartitioner
from latent_graphrag.application.label_service import GoldSubgraphLabelService
from latent_graphrag.application.partition_service import PartitionService


def test_partition_service_creates_deduped_refs_and_labels_fixture_questions():
    dataset = TinyFixtureDatasetAdapter()
    store = NetworkXGraphStore("fixture")
    store.upsert_triples(dataset.triples())
    snapshot = store.snapshot()

    subgraphs = PartitionService([RelationSlicePartitioner(), KHopEgoPartitioner(hops=2)]).partition(snapshot)
    store.save_subgraph_refs(subgraphs)

    assert subgraphs
    assert all(ref.metadata["edge_hash"] for ref in subgraphs)

    records = GoldSubgraphLabelService().build_records(list(dataset.questions("train")), subgraphs, store)
    assert {record.question_id for record in records} == {"fixture_q1", "fixture_q2"}
    assert all(record.positive_subgraph_ids for record in records)
