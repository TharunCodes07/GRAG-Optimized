from __future__ import annotations

import json
from pathlib import Path

from latent_graphrag.core.versioning import ArtifactManifest, VersionRef


class JsonModelRegistry:
    """Tiny local model registry. Replace with MLflow later."""

    name = "json_model_registry"

    def __init__(self, path: str | Path = "artifacts/registry/model_registry.json") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(json.dumps({"models": {}, "stages": {}}, indent=2), encoding="utf-8")

    def _load(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data: dict) -> None:
        self.path.write_text(json.dumps(data, indent=2, sort_keys=True, default=str), encoding="utf-8")

    def register(self, manifest: ArtifactManifest, stage: str = "candidate") -> None:
        data = self._load()
        data["models"][manifest.artifact_id] = manifest.to_dict()
        data["stages"][stage] = manifest.artifact_id
        self._save(data)

    def get_active(self, model_name: str) -> ArtifactManifest | None:
        data = self._load()
        artifact_id = data.get("stages", {}).get(model_name) or data.get("stages", {}).get("production")
        if not artifact_id:
            return None
        raw = data["models"][artifact_id]
        raw["depends_on"] = [VersionRef(**d) for d in raw.get("depends_on", [])]
        return ArtifactManifest(**raw)

    def get(self, artifact_id: str) -> ArtifactManifest | None:
        data = self._load()
        raw = data.get("models", {}).get(artifact_id)
        if raw is None:
            return None
        raw["depends_on"] = [VersionRef(**d) for d in raw.get("depends_on", [])]
        return ArtifactManifest(**raw)

    def promote(self, artifact_id: str, stage: str = "production") -> None:
        data = self._load()
        if artifact_id not in data["models"]:
            raise KeyError(f"Artifact not registered: {artifact_id}")
        data["stages"][stage] = artifact_id
        self._save(data)
