# Entorno aislado de la condición GEN: todas las cachés dentro de captura_virtual/gen/.
# Uso: . .\entorno.ps1   (luego llamar a $py)
$gen = $PSScriptRoot
$env:PIP_CACHE_DIR = Join-Path $gen "cache\pip"
$env:HF_HOME = Join-Path $gen "cache\huggingface"
$env:TORCH_HOME = Join-Path $gen "cache\torch"
$env:HF_HUB_DISABLE_TELEMETRY = "1"
$py = Join-Path $gen "venv\Scripts\python.exe"
