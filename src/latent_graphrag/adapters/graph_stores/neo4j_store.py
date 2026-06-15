from __future__ import annotations

from collections.abc import Iterable

from latent_graphrag.core.entities import GraphSnapshot, KnowledgeTriple, Subgraph, SubgraphRef
from latent_graphrag.core.errors import ProviderConfigurationError, SubgraphNotFoundError
from latent_graphrag.support.hashing import edge_set_hash


class Neo4jGraphStore:
    """Neo4j graph store using a fixed relationship type and parameterized values."""

    name = "neo4j"

    def __init__(self, uri: str, username: str, password: str, database: str | None = None, snapshot_name: str = "neo4j_graph") -> None:
        try:
            from neo4j import GraphDatabase
        except ImportError as exc:
            raise ProviderConfigurationError("Install the prod extra to use Neo4jGraphStore.") from exc
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self.database = database
        self.snapshot_name = snapshot_name
        self._subgraph_refs: dict[str, SubgraphRef] = {}

    def upsert_triples(self, triples: Iterable[KnowledgeTriple]) -> None:
        rows = [
            {
                "subject": triple.subject,
                "relation": triple.relation,
                "object": triple.object,
                "edge_id": triple.edge_id,
                "properties": triple.properties,
            }
            for triple in triples
        ]
        if not rows:
            return
        query = """
        UNWIND $rows AS row
        MERGE (s:Entity {id: row.subject})
        MERGE (o:Entity {id: row.object})
        MERGE (s)-[r:REL {edge_id: row.edge_id}]->(o)
        SET r.relation = row.relation, r.properties = row.properties
        """
        self._execute_write(query, {"rows": rows})

    def snapshot(self) -> GraphSnapshot:
        rows = self._execute_read(
            "MATCH (s:Entity)-[r:REL]->(o:Entity) RETURN s.id AS subject, r.relation AS relation, o.id AS object, r.properties AS properties"
        )
        triples = [
            KnowledgeTriple(row["subject"], row["relation"], row["object"], row.get("properties") or {})
            for row in rows
        ]
        return GraphSnapshot(
            id=f"graph_snapshot/{self.snapshot_name}/v1+{edge_set_hash(t.edge_id for t in triples)}",
            triples=triples,
            metadata={"provider": self.name, "edge_count": len(triples)},
        )

    def save_subgraph_refs(self, refs: Iterable[SubgraphRef]) -> None:
        for ref in refs:
            self._subgraph_refs[ref.id] = ref

    def fetch_subgraph(self, subgraph_id: str) -> Subgraph:
        ref = self._subgraph_refs.get(subgraph_id)
        if ref is None:
            raise SubgraphNotFoundError(f"Unknown subgraph: {subgraph_id}")
        rows = self._execute_read(
            """
            MATCH (s:Entity)-[r:REL]->(o:Entity)
            WHERE r.edge_id IN $edge_ids
            RETURN s.id AS subject, r.relation AS relation, o.id AS object, r.properties AS properties
            """,
            {"edge_ids": ref.edge_ids},
        )
        triples = [KnowledgeTriple(row["subject"], row["relation"], row["object"], row.get("properties") or {}) for row in rows]
        return Subgraph(ref=ref, triples=triples)

    def k_hop(self, entity_id: str, hops: int) -> Subgraph:
        rows = self._execute_read(
            """
            MATCH p = (seed:Entity {id: $entity_id})-[rels:REL*1..3]-(n:Entity)
            WHERE length(p) <= $hops
            UNWIND relationships(p) AS r
            WITH DISTINCT r
            MATCH (s:Entity)-[r]->(o:Entity)
            RETURN s.id AS subject, r.relation AS relation, o.id AS object, r.edge_id AS edge_id
            """,
            {"entity_id": entity_id, "hops": max(1, min(hops, 3))},
        )
        triples = [KnowledgeTriple(row["subject"], row["relation"], row["object"]) for row in rows]
        edge_ids = [triple.edge_id for triple in triples]
        ref = SubgraphRef(
            id=f"sg_neo4j_ego_{edge_set_hash(edge_ids)}",
            type=f"entity_ego_{hops}hop",
            node_ids=sorted({value for t in triples for value in (t.subject, t.object)}),
            edge_ids=edge_ids,
            metadata={"entity": entity_id, "hops": hops},
        )
        return Subgraph(ref=ref, triples=triples)

    def find_paths(self, source: str, target: str, max_hops: int) -> list[list[KnowledgeTriple]]:
        rows = self._execute_read(
            """
            MATCH p = shortestPath((s:Entity {id: $source})-[rels:REL*1..3]-(t:Entity {id: $target}))
            WHERE length(p) <= $max_hops
            RETURN [r IN relationships(p) | {
                subject: startNode(r).id,
                relation: r.relation,
                object: endNode(r).id
            }] AS triples
            """,
            {"source": source, "target": target, "max_hops": max(1, min(max_hops, 3))},
        )
        paths = []
        for row in rows:
            paths.append([KnowledgeTriple(item["subject"], item["relation"], item["object"]) for item in row["triples"]])
        return paths

    def close(self) -> None:
        self.driver.close()

    def _execute_write(self, query: str, params: dict | None = None) -> None:
        with self.driver.session(database=self.database) as session:
            session.execute_write(lambda tx: tx.run(query, **(params or {})).consume())

    def _execute_read(self, query: str, params: dict | None = None) -> list[dict]:
        with self.driver.session(database=self.database) as session:
            result = session.execute_read(lambda tx: list(tx.run(query, **(params or {}))))
        return [dict(record) for record in result]
