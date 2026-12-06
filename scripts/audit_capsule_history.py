"""Audit exact official MetaQA IDs against historical evaluation artifacts.

Identity-only audit: does not read or compare current answer scores. Sources
are explicit; zero overlap cannot establish absence from unavailable history.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re

ID = re.compile(r'metaqa:[123]-hop:vanilla:(?:test|dev):[0-9]+')


def audit(protocol, roots):
    current = {split: set(protocol[f'{split}_ids']) for split in ('dev', 'test')}
    all_ids, sources, errors = set(), [], []
    for root in roots:
        if not root.exists():
            errors.append({'path': str(root), 'error': 'missing source root'})
            continue
        for path in sorted(root.rglob('*')):
            if not path.is_file() or path.suffix.lower() not in ('.json', '.jsonl', '.csv'):
                continue
            if path.stat().st_size > 500_000_000:
                errors.append({'path': str(path), 'error': 'over 500MB; not scanned'})
                continue
            found, digest = set(), hashlib.sha256()
            try:
                with path.open('rb') as stream:
                    for line in stream:
                        digest.update(line)
                        found.update(ID.findall(line.decode('utf8', errors='replace')))
            except OSError as error:
                errors.append({'path': str(path), 'error': str(error)})
                continue
            if found:
                all_ids.update(found)
                sources.append(dict(path=str(path), sha256=digest.hexdigest(), unique_metaqa_ids=len(found),
                    **{f'{split}_overlap': sorted(ids & found) for split, ids in current.items()}))
    return dict(scope='Exact official sample IDs in declared JSON/JSONL/CSV sources; not question-text duplicates or unavailable histories.',
        roots=list(map(str, roots)), files_scanned_with_metaqa_ids=len(sources), historical_unique_ids=len(all_ids),
        historical_ids=sorted(all_ids), current_questions={s: len(ids) for s, ids in current.items()},
        overlap={s: dict(n=len(ids & all_ids), ids=sorted(ids & all_ids)) for s, ids in current.items()},
        sources=sources, errors=errors)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--roots', type=Path, nargs='+', required=True,
        help='Historical report/cache directories; exclude the current experiment output')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = audit(json.loads(args.protocol.read_text(encoding='utf8')), args.roots)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding='utf8')
    print(json.dumps(dict(historical_unique_ids=result['historical_unique_ids'],
        overlap={s: v['n'] for s, v in result['overlap'].items()}, errors=len(result['errors']))))


if __name__ == '__main__':
    main()
