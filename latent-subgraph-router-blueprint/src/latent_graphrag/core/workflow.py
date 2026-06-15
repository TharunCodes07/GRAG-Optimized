from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from latent_graphrag.core.versioning import ArtifactManifest


@dataclass
class WorkflowContext:
    """Mutable context passed between workflow steps."""

    config: dict[str, Any]
    code_version: str = "git:unknown"
    artifacts: dict[str, ArtifactManifest] = field(default_factory=dict)
    state: dict[str, Any] = field(default_factory=dict)

    def put_artifact(self, name: str, manifest: ArtifactManifest) -> None:
        self.artifacts[name] = manifest

    def get_artifact_id(self, name: str) -> str:
        return self.artifacts[name].artifact_id


@dataclass(frozen=True)
class StepResult:
    outputs: dict[str, ArtifactManifest] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    cache_hit: bool = False


class WorkflowStepPort(Protocol):
    name: str

    def input_signature(self, ctx: WorkflowContext) -> dict[str, Any]: ...

    def run(self, ctx: WorkflowContext) -> StepResult: ...
