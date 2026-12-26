# Condición GEN_REC_1536 para todos los objetos del Bloque A, en serie (Marigold no debe compartir GPU con
# Blender/Cycles: en paralelo se bloquearon por falta de VRAM). Por objeto: Marigold -> RS (capas 3-5) -> bake -> medidas.
# Salta lo ya hecho. Log: bloque_A/log_procesar_gen.txt
param([string[]]$Objetos)
$aqui = $PSScriptRoot
$blender = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
. (Join-Path (Split-Path $aqui) "captura_virtual\gen\entorno.ps1")
$dirs = Get-ChildItem "$aqui\objetos" -Directory | Sort-Object Name
if ($Objetos) { $dirs = $dirs | Where-Object { $n = $_.Name; $Objetos | Where-Object { $n.StartsWith($_) } } }
foreach ($d in $dirs) {
    $id = $d.Name
    if (Test-Path "$($d.FullName)\medidas\metricas_RAW_SOMB_GENREC1536.csv") { Write-Output "${id}: GEN ya hecho"; continue }
    Write-Output "${id}: GEN inicio $(Get-Date -Format s)"
    & $py "$aqui\gen_objeto.py" $id *> "$($d.FullName)\tratamientos\GEN\log_gen.txt"
    python "$aqui\rc_gen_objeto.py" $id
    & $blender -b --factory-startup "$($d.FullName)\captura\escena_normalizada.blend" --python "$aqui\bake_objeto.py" -- $id GENREC1536 *> "$($d.FullName)\bake\log_bake_gen.txt"
    python "$aqui\medir_objeto.py" $id RAW SOMB GENREC1536 *> "$($d.FullName)\medidas\log_medidas_gen.txt"
    Write-Output "${id}: GEN fin $(Get-Date -Format s) (medidas: $(Test-Path "$($d.FullName)\medidas\metricas_RAW_SOMB_GENREC1536.csv"))"
}
Write-Output "GEN todo $(Get-Date -Format s)"
