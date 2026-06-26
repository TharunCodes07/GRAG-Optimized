from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
from latent_graphrag.adapters.cache.decorators import CachedRouter, CachedTextEmbedder
from latent_graphrag.adapters.cache.in_memory_cache import InMemoryCache
from latent_graphrag.core.entities import RouteRequest, RouteResult
from latent_graphrag.core.versioning import CacheKeyBuilder


def test_local_artifact_store_writes_manifest_and_finds_signature(tmp_path):
    store = LocalArtifactStore(tmp_path)
    signature = CacheKeyBuilder.artifact_signature("step", {"input": "value"})
    manifest = store.write_json("example", "fixture", {"ok": True}, metadata={"signature": signature})

    assert store.read_json(manifest) == {"ok": True}
    found = store.find_by_signature(signature)
    assert found is not None
    assert found.artifact_id == manifest.artifact_id


def test_in_memory_cache_set_get_delete():
    cache = InMemoryCache()
    cache.set("key", {"value": 1})
    assert cache.get("key") == {"value": 1}
    cache.delete("key")
    assert cache.get("key") is None


def test_cached_text_embedder_preserves_order_and_reuses_hits():
    class CountingEmbedder:
        name = "counting"
        version = "counting/v1"
        dimension = 1

        def __init__(self):
            self.calls = []

        def embed(self, texts):
            self.calls.append(list(texts))
            return [[float(len(text))] for text in texts]

    inner = CountingEmbedder()
    cached = CachedTextEmbedder(inner, InMemoryCache())

    assert cached.embed(["aa", "bbb"]) == [[2.0], [3.0]]
    assert cached.embed(["bbb", "c", "aa"]) == [[3.0], [1.0], [2.0]]
    assert inner.calls == [["aa", "bbb"], ["c"]]


def test_cached_text_embedder_rejects_wrong_vector_count():
    class BadEmbedder:
        name = "bad"
        version = "bad/v1"
        dimension = 1

        def embed(self, texts):
            return []

    cached = CachedTextEmbedder(BadEmbedder(), InMemoryCache())

    try:
        cached.embed(["missing"])
    except ValueError as exc:
        assert "wrong number of vectors" in str(exc)
    else:
        raise AssertionError("Expected wrong vector count to fail")


def test_cached_router_key_includes_filters():
    class FilterAwareRouter:
        name = "filter_router"
        version = "filter_router/v1"

        def __init__(self):
            self.calls = 0

        def route(self, request):
            self.calls += 1
            suffix = request.filters.get("kind", "none")
            return [RouteResult(f"sg_{suffix}", 1.0, self.name)]

    inner = FilterAwareRouter()
    cached = CachedRouter(
        inner,
        InMemoryCache(),
        embedder_version="embedder/v1",
        graph_snapshot_id="graph/v1",
        registry_id="registry/v1",
    )

    base = {
        "question": "Who directed Titanic?",
        "question_embedding": [1.0],
        "top_k": 1,
    }
    first = cached.route(RouteRequest(**base, filters={"kind": "a"}))
    second = cached.route(RouteRequest(**base, filters={"kind": "b"}))
    first_again = cached.route(RouteRequest(**base, filters={"kind": "a"}))

    assert [route.subgraph_id for route in first] == ["sg_a"]
    assert [route.subgraph_id for route in second] == ["sg_b"]
    assert [route.subgraph_id for route in first_again] == ["sg_a"]
    assert inner.calls == 2
