"""Live local-model regression for the evidence-only MetaQA chat prompt.

Uses actual KB facts as the generation input, isolating prompting from retrieval.
This is a targeted generation check, not a retrieval/QA benchmark.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from src.web.prompts import ANSWER_PROMPT_VERSION, answer_messages, generation_facts
from src.web.providers import ChatProvider


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen3:4b-instruct")
    parser.add_argument("--output", default="tmp/studio-prompt-verification.json")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    kb = next((ROOT / "data/datasets/metaqa").rglob("kb.txt"))
    triples = [line.split("|") for line in kb.read_text(encoding="utf-8").splitlines()
               if "|directed_by|Christopher Nolan" in line or line.startswith("Titanic|directed_by|")]
    record = {"evidence_units": [{"text": f"{source} -[DIRECTED_BY]-> {target}", "metadata": {"triple": [source, "DIRECTED_BY", target]}}
                                 for source, _, target in triples]}
    model = ChatProvider("ollama", args.model)
    cases = [
        ("compound_movie_question", "Who took Titanic and what movies did Nolan take?", "Who directed [Titanic], and which films did [Christopher Nolan] direct?", generation_facts(record)),
        ("missing_evidence", "Who directed [Titanic]?", "Who directed [Titanic]?", generation_facts({})),
    ]
    results = []
    for name, question, resolved, facts in cases:
        response = model.chat(answer_messages(question, resolved, facts), on_delta=lambda _: None, max_tokens=900)
        text = response.text.casefold()
        if name == "compound_movie_question":
            missing = sorted({source for source, _, target in triples if target == "Christopher Nolan" and source.casefold() not in text})
            assert not missing, f"Supported film titles omitted: {missing}"
            assert all(target.casefold() in text for source, _, target in triples if source == "Titanic"), "A supported Titanic director was omitted"
            assert not any(phrase in text for phrase in ["possibly incorrect", "mainstream database", "not a real film"]), "Unsupported commentary returned"
        else:
            assert "james cameron" not in text and "jean negulesco" not in text, "Model answered from memory without evidence"
        print(f"PASS {name}\n{response.text}\n")
        results.append({"case": name, "answer": response.text, "usage": response.usage})
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"prompt_version": ANSWER_PROMPT_VERSION, "model": args.model, "results": results}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
