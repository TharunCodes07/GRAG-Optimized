param(
    [string]$BasePython = 'C:/Users/tharu/miniconda3/envs/torch-gpu/python.exe'
)
$ErrorActionPreference = 'Stop'
$workspace = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $workspace
$sourceRevision = '309f865eb2373ffaf1b9e375f30496841492d7b0'
$modelRevision = '246177e5cb70334c9831c0730864a93c836aac8f'
$cache = Join-Path $workspace 'artifacts/cache/laya'
New-Item -ItemType Directory -Force -Path "$cache/source", "$cache/pip" | Out-Null
$env:PIP_CACHE_DIR = "$cache/pip"
& $BasePython -m venv --system-site-packages .venv-laya
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
& .venv-laya/Scripts/python.exe -c @'
import io, json, pathlib, urllib.request, zipfile
p = pathlib.Path('artifacts/cache/laya')
sha = '309f865eb2373ffaf1b9e375f30496841492d7b0'
url = 'https://api.github.com/repos/NandhaKishorM/laya/zipball/' + sha
with urllib.request.urlopen(url, timeout=90) as response:
    archive = zipfile.ZipFile(io.BytesIO(response.read()))
    archive.extractall(p / 'source')
rev = '246177e5cb70334c9831c0730864a93c836aac8f'
for name in ['rl_agent_config.json', 'encoder/config.json', 'tokenizer/tokenizer.json', 'tokenizer/tokenizer_config.json', 'model.safetensors']:
    dest = p / 'base' / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        temp = dest.with_suffix(dest.suffix + '.download')
        urllib.request.urlretrieve('https://huggingface.co/convaiinnovations/laya/resolve/' + rev + '/' + name, temp)
        temp.replace(dest)
    print(name, dest.stat().st_size, flush=True)
'@
if ($LASTEXITCODE -ne 0) { throw 'pinned source/checkpoint download failed' }
$source = Get-ChildItem -LiteralPath "$cache/source" -Directory |
    Where-Object { $_.Name -like "NandhaKishorM-laya-$($sourceRevision.Substring(0,7))*" } | Select-Object -First 1
# Intentional minimal classic-encoder installation. Do not resolve optional
# Vega/vision dependencies or upgrade CUDA torch, transformers, or Pillow.
& .venv-laya/Scripts/python.exe -m pip install --no-deps $source.FullName
if ($LASTEXITCODE -ne 0) { throw 'Laya package installation failed' }
& .venv-laya/Scripts/python.exe -c "import laya, torch; assert torch.cuda.is_available(); print(laya.__version__, torch.__version__, torch.cuda.get_device_name())"
if ($LASTEXITCODE -ne 0) { throw 'CUDA verification failed' }
