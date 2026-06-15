from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
from latent_graphrag.adapters.cache.in_memory_cache import InMemoryCache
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
