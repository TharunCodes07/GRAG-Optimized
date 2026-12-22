"""Package or verify the frozen CapsulePath paper evidence without model inference."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'artifacts/cache'
PAPER = ROOT / 'final paper/latex source'
RELEASE = ROOT / 'artifacts/paper'
ARCHIVE = RELEASE / 'capsulepath_evidence.zip'
MANIFEST = RELEASE / 'capsulepath_evidence.json'
TREES = (
    'hop_depth_final', 'hop_depth_indexed',
    'capsule_paths/astra_paths_v2', 'capsule_paths/round2_design',
    'capsule_paths/round2_v1',
)
INPUTS = (
    'capsule_pool_width/preds_dev_cap24.json',
    'capsule_pool_width/preds_test_cap24.json',
    'microsoft_graphrag/fact_tokens.json',
    'microsoft_graphrag/input_manifest.json',
)
ROUND2 = 'capsule_paths/round2_v1/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def portable(name):
    name = name.replace('\\', '/')
    path = PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts and ':' not in name,
            f'Unsafe archive path: {name}')
    return name


def package():
    require(not ARCHIVE.exists() and not MANIFEST.exists(), 'Release already exists')
    files, external = {}, {}
    for tree in TREES:
        require((CACHE / tree).is_dir(), f'Missing source run: {tree}')
        for path in sorted((CACHE / tree).rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts:
                continue
            name = path.relative_to(CACHE).as_posix()
            if path.suffix == '.safetensors':
                external[name] = dict(sha256=sha(path.read_bytes()), bytes=path.stat().st_size,
                                      reason='External model weights; not required for table regeneration')
            else:
                files[name] = path
    for name in INPUTS:
        require((CACHE / name).is_file(), f'Missing frozen input: {name}')
        files[name] = CACHE / name
    RELEASE.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, path in sorted(files.items()):
            data = path.read_bytes()
            hashes[name] = sha(data)
            info = zipfile.ZipInfo(name, (2026, 12, 17, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    MANIFEST.write_text(json.dumps(dict(schema=1, archive_sha256=sha(ARCHIVE.read_bytes()),
        files=hashes, external_files=external), indent=2) + '\n', encoding='utf8')
    print(f'Packaged {len(hashes)} files; {ARCHIVE.stat().st_size / 2**20:.2f} MiB')


def verify(tables=False):
    manifest = json.loads(MANIFEST.read_text(encoding='utf8'))
    require(sha(ARCHIVE.read_bytes()) == manifest['archive_sha256'], 'Evidence ZIP hash mismatch')
    with zipfile.ZipFile(ARCHIVE) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), 'Duplicate ZIP entry')
        require(set(archive.namelist()) == set(manifest['files']), 'Evidence file set mismatch')
        for name, expected in manifest['files'].items():
            portable(name)
            require(sha(archive.read(name)) == expected, f'Evidence changed: {name}')
        read = lambda name: json.loads(archive.read(name))
        run = read(ROUND2 + 'complete_manifest.json')
        for name, expected in run['files'].items():
            key = ROUND2 + portable(name)
            actual = manifest['files'].get(key) or manifest['external_files'].get(key, {}).get('sha256')
            require(actual == expected, f'Frozen run member mismatch: {name}')
        code = {}
        for run_dir in ('capsule_paths/astra_paths_v2/', ROUND2):
            lock = read(run_dir + 'selection_lock.json')
            payload = dict(lock)
            stored = payload.pop('lock_sha256')
            require(sha(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()) == stored,
                    f'Selection lock changed: {run_dir}')
            code.update(lock['fingerprints']['code'])
        for name, expected in code.items():
            require(sha((ROOT / name).read_bytes()) == expected, f'Locked source changed: {name}')
        ledger = json.loads((PAPER / 'evidence/result_ledger.json').read_text())
        for name, expected in ledger['sources'].items():
            key = portable(name).removeprefix('artifacts/cache/')
            require(manifest['files'].get(key) == expected, f'Manuscript source changed: {name}')
        source_manifest = json.loads((PAPER / 'source_manifest.json').read_text())
        with zipfile.ZipFile(PAPER.parent / 'CapsulePath_IEEE_Source.zip') as source:
            for name, expected in source_manifest.items():
                data = (PAPER / portable(name)).read_bytes()
                require(sha(data) == expected, f'Paper source changed: {name}')
                require(source.read(name) == data, f'Overleaf ZIP differs: {name}')
        checks = json.loads((PAPER / 'evidence/publication_checks.json').read_text())
        require(sha((PAPER.parent / 'CapsulePath_IEEE.pdf').read_bytes()) == checks['pdf_sha256'],
                'Paper PDF changed')
        for name in ('inspect_dev.py', 'summarize_dev.py', 'audit_cohort_independent.py', 'finalize_artifacts.py'):
            folder = 'round2_design' if name in ('inspect_dev.py', 'summarize_dev.py') else 'round2_v1'
            require((ROOT / 'scripts/capsulepath_research' / name).read_bytes() ==
                    archive.read(f'capsule_paths/{folder}/{name}'), f'Research source changed: {name}')
        if tables:
            # The original authoring script locates this historical worktree layout.
            # Recreate it privately so verification never edits the delivered tables.
            with tempfile.TemporaryDirectory(prefix='capsulepath-tables-') as temp:
                base = Path(temp)
                cache = base / '.worktrees/laya-final/artifacts/cache'
                for name in archive.namelist():
                    target = cache / portable(name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(name))
                paper = base / 'final paper/latex source'
                shutil.copytree(PAPER, paper)
                subprocess.run([sys.executable, str(paper / 'evidence/build_tables.py')], check=True)
                for path in (PAPER / 'tables').glob('*.tex'):
                    expected = path.read_bytes()
                    generated = (paper / 'tables' / path.name).read_bytes().replace(b'\r\n', b'\n')
                    if b'\r\n' in expected:
                        generated = generated.replace(b'\n', b'\r\n')
                    require(expected == generated,
                            f'Regenerated table differs: {path.name}')
    print(f'Verified {len(manifest["files"])} archived files, {len(run["files"])} frozen run hashes '
          f'({len(manifest["external_files"])} external weight hash), {len(code)} locked source files, '
          'paper PDF and Overleaf source' + (', and all five regenerated tables' if tables else ''))


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('command', choices=('package', 'verify'))
    parser.add_argument('--tables', action='store_true', help='Regenerate and compare tables; requires NumPy')
    args = parser.parse_args()
    if args.command == 'package':
        package()
    else:
        verify(args.tables)


if __name__ == '__main__':
    main()
