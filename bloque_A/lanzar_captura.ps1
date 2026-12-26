# Lanza la captura virtual de los objetos del Bloque A, uno tras otro (un proceso de Blender por objeto).
# Salta los objetos que ya tienen las 3×96 fotos. Log por objeto en objetos/<id>/captura/log_captura.txt
# Uso: powershell -File lanzar_captura.ps1 [A01 A02 ...]
param([string[]]$Objetos)
$blender = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
$aqui = $PSScriptRoot
$dirs = Get-ChildItem "$aqui\objetos" -Directory | Sort-Object Name
if ($Objetos) { $dirs = $dirs | Where-Object { $n = $_.Name; $Objetos | Where-Object { $n.StartsWith($_) } } }
foreach ($d in $dirs) {
    $cap = Join-Path $d.FullName "captura"
    $hechas = (Get-ChildItem "$cap\*\fotos\*.jpg" -ErrorAction SilentlyContinue).Count
    if ($hechas -ge 288) { Write-Output "$($d.Name): ya capturado ($hechas fotos)"; continue }
    Write-Output "$($d.Name): inicio $(Get-Date -Format s)"
    & $blender -b "$cap\escena_normalizada.blend" --python "$aqui\captura_bloque_A.py" -- $d.Name *> "$cap\log_captura.txt"
    $hechas = (Get-ChildItem "$cap\*\fotos\*.jpg" -ErrorAction SilentlyContinue).Count
    Write-Output "$($d.Name): fin $(Get-Date -Format s), $hechas fotos, código $LASTEXITCODE"
}
