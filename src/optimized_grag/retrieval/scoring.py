from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class CapsuleScoreWeights:
    """Additive fusion weights for capsule routing.

    All component scores are in [0, 1]. Weights of signals that are not
    available for a query (no query embedding, no trained structural space)
    are dropped and the remaining weights renormalised, so a missing signal
    never silently caps the achievable score.
    """

    semantic: float = 0.45
    entity: float = 0.20
    seed: float = 0.20
    structural: float = 0.10
    proximity: float = 0.10
    source: float = 0.05

    @classmethod
    def from_config(cls, config) -> "CapsuleScoreWeights":
        return cls(
            semantic=config.capsule_semantic_weight,
            entity=config.capsule_entity_weight,
            seed=config.capsule_seed_weight,
            structural=config.capsule_structural_weight,
            proximity=config.capsule_proximity_weight,
            source=config.capsule_source_weight,
        )

    def active(
        self,
        *,
        semantic: bool = True,
        structural: bool = True,
        proximity: bool = True,
    ) -> dict[str, float]:
        weights = {
            "semantic": self.semantic if semantic else 0.0,
            "entity": self.entity,
            "seed": self.seed,
            "structural": self.structural if structural else 0.0,
            "proximity": self.proximity if proximity else 0.0,
            "source": self.source,
        }
        total = sum(weights.values())
        if total <= 0:
            return {name: 0.0 for name in weights}
        return {name: value / total for name, value in weights.items()}
