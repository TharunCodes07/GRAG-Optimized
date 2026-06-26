from __future__ import annotations

import argparse
import json

from latent_graphrag.cli.common import load_yaml
from latent_graphrag.cli.workflow_support import LocalWorkflowExecutor, run_executor_step, serializable, workflow_sequence


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local GraphRAG MVP workflow.")
    parser.add_argument("--workflow", default="configs/workflow_metaqa_mvp.yaml")
    parser.add_argument("--config", default="configs/experiments_metaqa_mvp.yaml")
    args = parser.parse_args(argv)

    workflow = load_yaml(args.workflow)
    executor = LocalWorkflowExecutor(load_yaml(args.config))

    outputs = {}
    for step in workflow_sequence(workflow):
        outputs[step] = run_executor_step(executor, step)

    print(json.dumps(serializable(outputs), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
