from pathlib import Path
import json
import re
import fitz
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
pdf = ROOT/'tmp/thesis-build/mythesis.pdf'
out = ROOT/'tmp/thesis-qa'
out.mkdir(parents=True, exist_ok=True)
doc = fitz.open(pdf)
all_text = '\n'.join(page.get_text() for page in doc)
bad = [s for s in ['MultiHop-RAG','2Wiki','HotpotQA','xxxxx','WRITE YOUR','??'] if s.casefold() in all_text.casefold()]
assert not bad, ('unexpected text', bad)
figure_pages = []
issues = []
for i,page in enumerate(doc):
    text=page.get_text()
    if re.search(r'Figure \d+\.\d+\.', text): figure_pages.append(i+1)
    for b in page.get_text('blocks'):
        if b[0]<10 or b[2]>page.rect.width-10 or b[1]<10 or b[3]>page.rect.height-10:
            issues.append({'page':i+1,'bbox':list(b[:4]),'text':b[4][:80]})
    page.get_pixmap(matrix=fitz.Matrix(1.15,1.15),alpha=False).save(str(out/f'page-{i+1:03}.png'))
for start in range(0,len(doc),12):
    sheet=Image.new('RGB',(1200,1776),'#e7e9ed')
    draw=ImageDraw.Draw(sheet)
    for j in range(12):
        i=start+j
        if i>=len(doc):break
        im=Image.open(out/f'page-{i+1:03}.png');im.thumbnail((388,414))
        x=(j%3)*400+(400-im.width)//2;y=(j//3)*444+22
        sheet.paste(im,(x,y));draw.text(((j%3)*400+12,(j//3)*444+4),f'PDF page {i+1}',fill='black')
    sheet.save(out/f'contact-{start//12+1:02}.png')
data={'pages':len(doc),'figure_pages':figure_pages,'outside_page_blocks':issues,
      'word_count':len(all_text.split()),'fonts':sorted({f[3] for p in doc for f in p.get_fonts()})}
(out/'inspection.json').write_text(json.dumps(data,indent=2))
(out/'extracted_text.txt').write_text(all_text,encoding='utf-8')
print(json.dumps(data,indent=2))
