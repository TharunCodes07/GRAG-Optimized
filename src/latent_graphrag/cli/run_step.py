from __future__ import annotations

import argparse
import json

from latent_graphrag.cli.common import load_yaml
from latent_graphrag.cli.workflow_support import LocalWorkflowExecutor, SUPPORTED_STEPS, run_executor_step, serializable


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one local workflow step.")
    parser.add_argument("--workflow", default="configs/workflow_metaqa_mvp.yaml")
    parser.add_argument("--config", default="configs/experiments_metaqa_mvp.yaml")
    parser.add_argument("--step", required=True, choices=sorted(SUPPORTED_STEPS))
    args = parser.parse_args(argv)

    _ = load_yaml(args.workflow)
    executor = LocalWorkflowExecutor(load_yaml(args.config))

    result = run_executor_step(executor, args.step)
    print(json.dumps(serializable(result), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
