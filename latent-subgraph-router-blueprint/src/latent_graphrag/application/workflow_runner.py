from __future__ import annotations

from latent_graphrag.core.ports import ArtifactStorePort
from latent_graphrag.core.versioning import CacheKeyBuilder
from latent_graphrag.core.workflow import StepResult, WorkflowContext, WorkflowStepPort


class WorkflowRunner:
    """Runs workflow steps with artifact-level caching.

    This is intentionally small. A real implementation can later be replaced by
    Prefect/Airflow while keeping WorkflowStepPort stable.
    """

    def __init__(self, artifact_store: ArtifactStorePort, steps: dict[str, WorkflowStepPort]) -> None:
        self.artifact_store = artifact_store
        self.steps = steps

    def run_step(self, step_name: str, ctx: WorkflowContext, use_cache: bool = True) -> StepResult:
        step = self.steps[step_name]
        signature_payload = step.input_signature(ctx)
        signature = CacheKeyBuilder.artifact_signature(step.name, signature_payload)

        if use_cache:
            cached = self.artifact_store.find_by_signature(signature)
            if cached is not None:
                ctx.put_artifact(step.name, cached)
                return StepResult(outputs={step.name: cached}, cache_hit=True)

        result = step.run(ctx)
        for name, manifest in result.outputs.items():
            ctx.put_artifact(name, manifest)
        return result
