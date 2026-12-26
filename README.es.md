# Estudio sobre de-lighting de texturas: código y resultados

English version: [README.md](README.md).

Código del estudio sobre la eliminación de iluminación (*de-lighting*) en texturas fotogramétricas de objetos patrimoniales. El estudio usa una captura virtual con verdad de referencia, de modo que el albedo, el relieve y el sombreado exactos de cada objeto son conocidos y la pérdida de rasgos documentales puede medirse rasgo a rasgo.

Los datos (texturas horneadas, fotografías renderizadas, rasgos, medidas y anotaciones) ocupan demasiado para este repositorio. Se publicarán en un repositorio de datos abierto cuando salga el artículo, y el enlace se añadirá aquí.

## Reproducir los resultados del artículo

Las tablas, la estadística y las figuras se pueden volver a generar con las tablas de resultados de este repositorio, sin descargar los datos:

```
pip install -r requirements.txt
python articulo/figures_en.py                    # figuras del artículo -> articulo/figures_en/
python bloque_A/analisis/bootstrap_weber.py      # columnas L* y Weber de la Tabla 3
```

La correspondencia entre cada tabla o figura y su archivo de `resultados/` está en el [README en inglés](README.md).

## Estructura

| Ruta | Contenido |
|---|---|
| `captura_virtual.py` | Captura virtual en Blender: órbita de cámaras, tres iluminaciones (difusa, direccional y sol) y pases EXR con albedo y sombreado exactos |
| `captura_virtual/` | Flujo del estudio piloto: reconstrucción (`rc_proyecto/`), horneado al UV original y medidas (`bake/`), condición generativa con Marigold (`gen/`) y rasgos e índice de preservación (`rasgos/`) |
| `bloque_A/` | El mismo flujo generalizado a los 10 objetos del Bloque A (Smithsonian 3D, CC0) |
| `bloque_A/analisis/` | Modelo mixto, bootstrap por objeto, rasgos exagerados o invertidos, compromiso limpiar–conservar y sensibilidad con contraste de Weber |
| `articulo/` | Recortes y figuras del artículo, muestra ciega para el segundo anotador y concordancia entre anotadores |
| `resultados/` | Tablas finales que usan las figuras y el análisis (IP por rasgo, resúmenes, bootstrap) |

## Datos

Cuando el depósito de datos esté disponible, descárguelo y descomprímalo en la raíz del repositorio. Quedarán `bloque_A/objetos/<id>/` y `anotacion/`, que son las rutas que esperan los scripts.

## Requisitos

- Blender 5.2 LTS (Cycles), para la captura, la normalización y el horneado.
- RealityScan 2.2 con licencia de línea de comandos, para la reconstrucción. La ruta del ejecutable se indica con la variable de entorno `REALITYSCAN_EXE`.
- Python 3.12 con `requirements.txt` para medidas, análisis y figuras.
- Un entorno aparte con `requirements-gen.txt` y GPU CUDA para la condición generativa (Marigold-IID-Lighting v1.1). `captura_virtual/gen/entorno.ps1` mantiene sus cachés dentro de `captura_virtual/gen/`.
- Substance 3D Sampler y Agisoft Texture De-Lighter para los dos tratamientos manuales. Sus resultados están en el depósito de datos.

## Flujo del Bloque A

Los pasos se ejecutan desde `bloque_A/`. `<id>` es el identificador del objeto (`A01_dave_jar`, …).

1. **Descarga y licencias.** `python descargar_bloque_A.py` y `python licencias_bloque_A.py` escriben `catalogo.csv`, `fuente.json` y `licencia.txt`.
2. **Normalización.** `blender -b --factory-startup --python normalizar_objetos.py` pasa cada objeto a metros, con Z arriba y centrado en el origen (`normalizacion.csv`).
3. **Captura virtual.** `lanzar_captura.ps1` ejecuta `captura_bloque_A.py` en Blender para cada objeto (288 fotos y sus pases EXR).
4. **Reconstrucción, horneado y medidas.** `procesar_capturados.ps1` encadena `rc_objeto.py`, `bake_objeto.py` (tareas `gt sombreado RAW`) y `medir_objeto.py`.
5. **Condición generativa.** `procesar_gen.ps1` encadena `gen_objeto.py`, `rc_gen_objeto.py`, `bake_objeto.py` (tarea `GENREC1536`) y `medir_objeto.py`. `verificar_gen.py`, `verificar_gen_desplazamiento.py` y `verificar_resolucion_1536.py` comprueban que la pérdida de rasgos no es un artefacto del proceso.
6. **Tratamientos manuales.** `preparar_tratamientos_manuales.py` prepara las texturas y los modelos de entrada y el protocolo para el operador. `normalizar_tratamientos.py` normaliza los nombres de las exportaciones, `registro_presets_ss.py` registra el preset de Sampler (`tratamientos_SS_presets.csv`) y `relleno_para_sampler.py` es la variante para los atlas en los que Sampler no calcula el material.
7. **Rasgos e índice de preservación.** `python rasgos_objeto.py <id>` extrae los rasgos candidatos (relieve, trazo, mancha y detalle) y `python ip_objeto.py <id> RAW SOMB GENREC1536 SS ATD` calcula el IP por rasgo. `python ip_weber.py` lo repite con contraste de Weber y logarítmico, y `python sr_pendiente.py` calcula la pendiente del sombreado residual (cantidad de sombra que queda), que complementa a la correlación SR.
8. **Resumen y análisis.** `python resumen_bloque_A.py RAW SOMB GENREC1536 SS ATD`, y después `analisis/analisis_ip.py`, `analisis/bootstrap_objetos.py`, `analisis/bootstrap_weber.py` y `analisis/exagerados_h3.py`.

## Artículo

Desde la raíz del repositorio:

- `python articulo/muestra_ciega.py` vuelve a generar la muestra del 30 % de los rasgos (semilla 2026), las fichas y las hojas de anotación.
- `python articulo/concordancia_anotadores.py` calcula la kappa de Cohen, la sensibilidad de los contrastes al subconjunto de rasgos reales por consenso y H1 con el tipo asignado por los anotadores.
- `python articulo/recortes.py final …` genera los recortes de las figuras; `python articulo/figures_en.py`, las figuras del artículo, en inglés, y `python articulo/figuras.py`, las del borrador en español.

## Condiciones

| Código | Condición |
|---|---|
| `GT` | Albedo de referencia (textura original del modelo) |
| `RAW` | Textura fotogramétrica sin tratar |
| `SOMB` | Control con solo sombra: albedo de referencia por el sombreado exacto (SHD en el artículo) |
| `GENREC1536` | GEN en el artículo. Albedo generativo foto a foto (Marigold-IID-Lighting v1.1, resolución de proceso 1536) |
| `SS` | Substance 3D Sampler, filtro Delight |
| `ATD` | Agisoft Texture De-Lighter, guiado por trazos |

## Licencia

Código bajo licencia MIT (`LICENSE`). Los modelos 3D de origen son de Smithsonian 3D con licencia CC0. Sus fichas y licencias están en `bloque_A/catalogo.csv` y en el depósito de datos.
