# Custom capsule construction

`centrality.py` computes deterministic sampled Brandes shortest-path betweenness on the undirected simple topology, normalized by its maximum. Sampling runs offline with a fixed seed (16 sources by default); it is an approximation whose usefulness must be checked against the degree ablation.

`regions.py` performs bounded connected growth. It can reuse boundary connectors to group otherwise isolated unassigned leaves. This custom procedure uses neither community-detection labels nor Leiden/PageRank.

`anchors.py` selects a connector first, then anchors with greater marginal neighborhood coverage. `capsule_builder.py` grows connected capsules with node/edge/hop limits, relation/direction-balanced fan-out, preference for uncovered nodes, and a bounded allowance for crossing a region boundary. Hubs are throttled rather than deleted.

`validation.py` reconstructs an anchor-rooted spanning tree from retained edges, then adds budgeted internal facts. It recalculates memberships, summaries and statistics together. No dangling endpoint is valid. `pipeline.py` adds coverage capsules until every node is represented.

`supergraph.py` links canonical capsule owners across graph edges in linear edge time and stores every omitted fact in `portal_edge_ids`. Node coverage does not imply fact coverage. Reports expose both ordinary capsule edge coverage and capsule-plus-portal coverage.

Native learned-plan retrieval can traverse all facts represented by capsules plus portals. It is not confined to the initial top-k capsules. The `capsules` retrieval scope enforces that restriction for an honest ablation. Document retrieval uses capsule and dense sources. See the root correction report for measured quality and cost; the algorithm alone does not guarantee 70% QA accuracy.

`max_overlap_ratio` reserves a fraction of the configured maximum node budget for boundary nodes. It is an absolute boundary allowance; the observed overlap fraction of a partially filled capsule can be larger. `max_hub_ratio` is diagnostic, not a reason to delete a connector.
