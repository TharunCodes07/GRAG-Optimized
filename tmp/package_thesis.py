from pathlib import Path
import hashlib
import json
import shutil
import zipfile

import fitz

root = Path(__file__).resolve().parents[1]
source = root / 'output/thesis/MetaQA_Thesis'
compiled = root / 'tmp/thesis-build/mythesis.pdf'
pdf = root / 'output/pdf/MetaQA_Thesis_Minimal.pdf'
archive = root / 'output/thesis/MetaQA_Thesis_Source.zip'
pdf.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(compiled, pdf)
doc = fitz.open(pdf)
inspection = json.loads((root / 'tmp/thesis-qa/inspection.json').read_text())
assert len(doc) == inspection['pages'] and not inspection['outside_page_blocks']
fonts = {f[0] for page in doc for f in page.get_fonts()}
assert all(doc.extract_font(xref)[3] for xref in fonts), 'Unembedded font'
text = '\n'.join(page.get_text() for page in doc)
for required in ['Dhruv A P', 'Renny Harlin D', 'Suganth K', 'Tharunkumar S',
                 'Dr. Archudha A', 'MetaQA Results and Discussion']:
    assert required in text, required
for forbidden in ['MultiHop-RAG', '2Wiki', 'HotpotQA', 'MuSiQue', 'xxxxx', 'WRITE YOUR', '??',
                  'Reproduction Commands', 'Implementation Map', 'Compiling the Thesis',
                  'Source Register', 'Verification and Evidence Provenance', 'SHA-256',
                  'README.md', 'reports/corrected_v6', 'evidence/']:
    assert forbidden.casefold() not in text.casefold(), forbidden
checks = json.loads((source / 'evidence/verification.json').read_text())
assert len(checks['checks']) == 20 and checks['generation_ids_match']
assert all(c.get('means_and_p95_match', c.get('paired_ids_match')) for c in checks['checks'])
files = sorted(p for p in source.rglob('*') if p.is_file()
               and (p.suffix in {'.tex', '.bib', '.png', '.dat'} or p.name == 'README.md'))
assert len(list((source / 'figures').glob('*.tex'))) == 11
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
    for path in files:
        assert path.suffix not in {'.aux', '.log', '.pdf', '.pyc'}, path
        z.write(path, path.relative_to(source).as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert 'mythesis.tex' in z.namelist()
    assert not any(n.startswith('evidence/') or n.endswith('.py') for n in z.namelist())
    assert all(z.read(p.relative_to(source).as_posix()) == p.read_bytes() for p in files)
assert pdf.read_bytes() == compiled.read_bytes()
print(json.dumps({'pdf': str(pdf), 'pages': len(doc), 'embedded_fonts': len(fonts),
                  'figures': 11, 'verified_checks': len(checks['checks']),
                  'source_files': len(files), 'archive': str(archive),
                  'pdf_bytes': pdf.stat().st_size, 'zip_bytes': archive.stat().st_size,
                  'pdf_sha256': hashlib.sha256(pdf.read_bytes()).hexdigest()}, indent=2))
