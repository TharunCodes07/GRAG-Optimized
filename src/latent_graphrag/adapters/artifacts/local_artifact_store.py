from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Any

from latent_graphrag.core.versioning import ArtifactManifest, VersionRef, stable_json_hash


class LocalArtifactStore:
    """Local filesystem artifact store with manifest files.

    This is the first implementation. Later it can be swapped with S3/MinIO/MLflow.
    """

    name = "local_artifact_store"

    def __init__(self, root: str | Path = "artifacts", code_version: str = "git:unknown") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.code_version = code_version

    def _artifact_dir(self, artifact_type: str, name: str, content_hash: str) -> Path:
        safe_name = name.replace("/", "_").replace(":", "_")
        return self.root / artifact_type / f"{safe_name}+{content_hash[:8]}"

    def write_json(self, artifact_type: str, name: str, payload: Any, metadata: dict[str, Any] | None = None) -> ArtifactManifest:
        content_hash = stable_json_hash(payload)
        artifact_dir = self._artifact_dir(artifact_type, name, content_hash)
        artifact_dir.mkdir(parents=True, exist_ok=True)

        payload_path = artifact_dir / "data.json"
        tmp_path = artifact_dir / "data.json.tmp"
        tmp_path.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")
        tmp_path.replace(payload_path)

        artifact_id = f"{artifact_type}/{name}/v1+{content_hash[:8]}"
        manifest = ArtifactManifest(
            artifact_id=artifact_id,
            artifact_type=artifact_type,
            version="v1",
            path=str(payload_path),
            code_version=self.code_version,
            content_hash=content_hash,
            config_hash=(metadata or {}).get("config_hash", ""),
            depends_on=[VersionRef(**d) for d in (metadata or {}).get("depends_on", [])],
            provider=(metadata or {}).get("provider"),
            params=(metadata or {}).get("params", {}),
            metrics=(metadata or {}).get("metrics", {}),
            metadata=metadata or {},
        )
        (artifact_dir / "manifest.json").write_text(json.dumps(manifest.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
        return manifest

    def read_json(self, manifest: ArtifactManifest) -> Any:
        return json.loads(Path(manifest.path).read_text(encoding="utf-8"))

    def write_bytes(
        self,
        artifact_type: str,
        name: str,
        payload: bytes,
        metadata: dict[str, Any] | None = None,
    ) -> ArtifactManifest:
        content_hash = hashlib.sha256(payload).hexdigest()
        artifact_dir = self._artifact_dir(artifact_type, name, content_hash)
        artifact_dir.mkdir(parents=True, exist_ok=True)

        payload_path = artifact_dir / "data.bin"
        tmp_path = artifact_dir / "data.bin.tmp"
        tmp_path.write_bytes(payload)
        tmp_path.replace(payload_path)

        artifact_id = f"{artifact_type}/{name}/v1+{content_hash[:8]}"
        manifest = ArtifactManifest(
            artifact_id=artifact_id,
            artifact_type=artifact_type,
            version="v1",
            path=str(payload_path),
            code_version=self.code_version,
            content_hash=content_hash,
            config_hash=(metadata or {}).get("config_hash", ""),
            depends_on=[VersionRef(**d) for d in (metadata or {}).get("depends_on", [])],
            provider=(metadata or {}).get("provider"),
            params=(metadata or {}).get("params", {}),
            metrics=(metadata or {}).get("metrics", {}),
            metadata=metadata or {},
        )
        (artifact_dir / "manifest.json").write_text(json.dumps(manifest.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
        return manifest

    def read_bytes(self, manifest: ArtifactManifest) -> bytes:
        return Path(manifest.path).read_bytes()

    def read_manifest(self, manifest_path: str | Path) -> ArtifactManifest:
        data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        data["depends_on"] = [VersionRef(**d) for d in data.get("depends_on", [])]
        return ArtifactManifest(**data)

    def find_by_artifact_id(self, artifact_id: str) -> ArtifactManifest | None:
        for manifest_path in self.root.glob("**/manifest.json"):
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            if data.get("artifact_id") != artifact_id:
                continue
            data["depends_on"] = [VersionRef(**d) for d in data.get("depends_on", [])]
            return ArtifactManifest(**data)
        return None

    def find_by_signature(self, signature: str) -> ArtifactManifest | None:
        # Minimal skeleton. Production should maintain a signature index.
        for manifest_path in self.root.glob("**/manifest.json"):
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            if data.get("metadata", {}).get("signature") == signature:
                deps = [VersionRef(**d) for d in data.get("depends_on", [])]
                data["depends_on"] = deps
                return ArtifactManifest(**data)
        return None
