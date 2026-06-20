from __future__ import annotations

import argparse
import json
from pathlib import Path

from latent_graphrag.adapters.datasets.metaqa import MetaQADatasetAdapter


METAQA_DRIVE_FOLDER = "https://drive.google.com/drive/folders/0B-36Uca2AvwhTWVFSUZqRXVtbUE?resourcekey=0-kdv6ho5KcpEXdI2aUdLn_g&usp=sharing"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download or verify the official MetaQA dataset layout.")
    parser.add_argument("--root", default="data/raw/metaqa_full")
    parser.add_argument("--url", default=METAQA_DRIVE_FOLDER)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not args.check_only and not list(root.glob("**/kb.txt")):
        try:
            import gdown
        except ImportError:
            print(
                json.dumps(
                    {
                        "status": "missing_downloader",
                        "message": "Install gdown or place the MetaQA files manually.",
                        "expected_root": str(root),
                        "url": args.url,
                    },
                    indent=2,
                )
            )
            return 2
        gdown.download_folder(args.url, output=str(root), quiet=False, use_cookies=False)

    stats = _stats(root)
    print(json.dumps(stats, indent=2, sort_keys=True))
    return 0 if stats["ready"] else 1


def _stats(root: Path) -> dict:
    adapter = MetaQADatasetAdapter(root)
    triples = list(adapter.triples())
    questions = []
    for split in ("train", "dev", "test"):
        questions.extend(adapter.questions(split))
    required = {
        "kb": bool(list(root.glob("**/kb.txt"))),
        "one_hop_train": bool(list(root.glob("**/1-hop/vanilla/qa_train.txt"))),
        "two_hop_train": bool(list(root.glob("**/2-hop/vanilla/qa_train.txt"))),
        "three_hop_train": bool(list(root.glob("**/3-hop/vanilla/qa_train.txt"))),
    }
    return {
        "ready": bool(triples and questions),
        "root": str(root),
        "triple_count": len(triples),
        "question_count": len(questions),
        "required_files": required,
    }


if __name__ == "__main__":
    raise SystemExit(main())
