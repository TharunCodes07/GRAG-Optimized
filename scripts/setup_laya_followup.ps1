param(
    [string]$BasePython = 'C:/Users/tharu/miniconda3/envs/torch-gpu/python.exe',
    [string]$PriorCache = 'C:/Users/tharu/.t3/worktrees/Final - yr - multi sub/t3-9767d04d-67654d274cdf560e/artifacts/cache/laya'
)
$ErrorActionPreference = 'Stop'
$workspace = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $workspace
$cache = Join-Path $workspace 'artifacts/cache/laya_followup'
New-Item -ItemType Directory -Force -Path $cache | Out-Null
# Copy before loading/installing: upstream can repair tokenizer configuration
# or produce build metadata. The prior environment/cache is read-only input.
if (-not (Test-Path -LiteralPath "$cache/base/model.safetensors")) {
    Copy-Item -LiteralPath "$PriorCache/base" -Destination "$cache/base" -Recurse
}
if (-not (Test-Path -LiteralPath "$cache/source/pyproject.toml")) {
    Copy-Item -LiteralPath "$PriorCache/source/NandhaKishorM-laya-309f865" -Destination "$cache/source" -Recurse
}
$env:PIP_CACHE_DIR = "$cache/pip"
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
& $BasePython -m venv --system-site-packages .venv-laya
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
& .venv-laya/Scripts/python.exe -m pip install --no-deps --no-build-isolation "$cache/source"
if ($LASTEXITCODE -ne 0) { throw 'pinned local Laya installation failed' }
& .venv-laya/Scripts/python.exe -m pip install --no-deps bitsandbytes==0.48.2
if ($LASTEXITCODE -ne 0) { throw 'isolated INT8 backend installation failed' }
& .venv-laya/Scripts/python.exe -c "import laya, torch, bitsandbytes, PIL; assert torch.cuda.is_available(); print(laya.__version__, torch.__version__, bitsandbytes.__version__, PIL.__version__)"
if ($LASTEXITCODE -ne 0) { throw 'CUDA verification failed' }
