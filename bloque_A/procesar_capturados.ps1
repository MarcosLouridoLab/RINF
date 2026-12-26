# Procesa (RS -> bake -> medidas RAW/SOMB) cada objeto en cuanto su captura está completa (288 fotos),
# en paralelo con la captura de los siguientes. Salta lo ya hecho. Termina cuando los 10 están procesados.
# Log: bloque_A/log_procesar.txt
$aqui = $PSScriptRoot
$blender = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
function Hecho($d) { Test-Path (Join-Path $d.FullName "medidas\metricas_RAW_SOMB.csv") }
while ($true) {
    $dirs = Get-ChildItem "$aqui\objetos" -Directory | Sort-Object Name
    $pendientes = $dirs | Where-Object { -not (Hecho $_) }
    if (-not $pendientes) { Write-Output "todo procesado $(Get-Date -Format s)"; break }
    $listo = $pendientes | Where-Object { (Get-ChildItem "$($_.FullName)\captura\*\fotos\*.jpg" -ErrorAction SilentlyContinue).Count -ge 288 } | Select-Object -First 1
    if (-not $listo) { Start-Sleep -Seconds 120; continue }
    $id = $listo.Name
    Write-Output "${id}: inicio procesado $(Get-Date -Format s)"
    if (-not (Test-Path "$($listo.FullName)\rc\resumen_rc.json")) { python "$aqui\rc_objeto.py" $id }
    if (-not (Test-Path "$($listo.FullName)\bake\gt")) {
        & $blender -b --factory-startup "$($listo.FullName)\captura\escena_normalizada.blend" --python "$aqui\bake_objeto.py" -- $id gt sombreado RAW *> "$($listo.FullName)\bake\log_bake.txt"
    }
    python "$aqui\medir_objeto.py" $id RAW SOMB *> "$($listo.FullName)\medidas\log_medidas.txt"
    Write-Output "${id}: fin procesado $(Get-Date -Format s) (medidas: $(Hecho $listo))"
}
