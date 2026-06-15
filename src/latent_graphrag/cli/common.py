from __future__ import annotations

from pathlib import Path
from typing import Any

from latent_graphrag.infra.config_loader import load_config


def load_yaml(path: str | Path) -> dict[str, Any]:
    return load_config(path)
