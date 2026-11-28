"""Run the three frozen QA gates sequentially, retaining logs and failures."""
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime,timezone

root=Path(__file__).resolve().parents[1]
out=root/'artifacts/cache/laya_mixed'
for dataset in ('2wiki','multihop_rag','metaqa'):
    with (out/f'qa_{dataset}.log').open('w',encoding='utf8') as log:
        subprocess.run([sys.executable,'scripts/laya_mixed_qa.py','--dataset',dataset],cwd=root,
            stdout=log,stderr=subprocess.STDOUT,check=True)
(out/'qa_finished.json').write_text(json.dumps(dict(completed=True,utc=datetime.now(timezone.utc).isoformat()))+'\n',encoding='utf8')
