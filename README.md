# Texture de-lighting study: code and results

Code for a study of what de-lighting removes from photogrammetric textures. Ten scans of real objects are photographed virtually, so the exact albedo, normals and shading of every object are known, and the loss of surface features can be measured one by one for each de-lighting treatment.

Versión en español: [README.es.md](README.es.md). Script comments are mostly in Spanish.

The data (baked textures, rendered photographs, features, measurements and annotations) are too large for this repository. They will be released in an open data repository when the paper is published, and the link will be added here.

## Reproduce the results of the paper

Tables, statistics and figures can be regenerated from the result tables in this repository, without downloading the data:

```
pip install -r requirements.txt
python articulo/figures_en.py                    # figures of the paper -> articulo/figures_en/
python bloque_A/analisis/bootstrap_weber.py      # L* and Weber columns of Table 3
```

| In the paper | File in `resultados/` |
|---|---|
| Table 2 | `resumen_bloque_A.csv`, `medianas_RAW_SOMB_GENREC1536_SS_ATD.csv` |
| Table 3 | `bootstrap_contrastes.csv`, `bootstrap_contrastes_L_weber_log.csv` |
| Fig. 7 | `verificacion_gen.csv` |
| Fig. 8 | `h3_RAW_SOMB_GENREC1536_SS_ATD.csv` |
| Fig. 9 | `exagerados_RAW_SOMB_GENREC1536_SS_ATD.csv` |
| Section 4.3, alignment of the generative albedo | `verificacion_gen_desplazamiento.csv` |
| Section 4.3, processing resolution | `verificacion_resolucion_1536.csv` |
| Section 4.5, slope of residual shading | `sr_pendiente_direccional.csv` |
| Section 4.6, geometric and chromatic features | `bootstrap_h1.csv` |
| Table S2 | `medianas_L_weber_log.csv` |
| Table S3 | `modelo_mixto_contrastes.csv`, `modelo_mixto_salida.txt` |

The files behind Table S4 and the annotator agreement are in `anotacion/`, in the data deposit.

## Structure

| Path | Content |
|---|---|
| `captura_virtual.py` | Virtual capture in Blender: camera orbit, three lightings (diffuse, directional, solar) and EXR passes with exact albedo and shading |
| `captura_virtual/` | Pipeline of the pilot object: reconstruction (`rc_proyecto/`), baking to the original UV layout and measurements (`bake/`), generative condition with Marigold (`gen/`), features and preservation index (`rasgos/`) |
| `bloque_A/` | The same pipeline for the ten objects of the study (Smithsonian 3D, CC0) |
| `bloque_A/analisis/` | Mixed model, object bootstrap, exaggerated and inverted features, trade-off analysis, Weber sensitivity |
| `articulo/` | Crops and figures, blind sample for annotation, inter-annotator agreement |
| `resultados/` | Final tables used by the analysis and the figures |

## Data

Once the data deposit is available, download it and unzip every file in the root of this repository. This creates `bloque_A/objetos/<id>/` and `anotacion/`, the paths that the scripts expect.

## Requirements

- Blender 5.2 LTS (Cycles): normalisation, capture and baking.
- RealityScan 2.2 with a command-line licence. Set the path of the executable in the environment variable `REALITYSCAN_EXE`.
- Python 3.12 with `requirements.txt`: measurements, analysis and figures.
- A separate environment with `requirements-gen.txt` and a CUDA GPU for the generative condition (Marigold-IID-Lighting v1.1).
- Substance 3D Sampler and Agisoft Texture De-Lighter for the two manual treatments. Their outputs are in the data deposit.

## Pipeline

Run from `bloque_A/`. `<id>` is the object identifier (`A01_dave_jar`, …).

1. **Download and licences.** `python descargar_bloque_A.py`, `python licencias_bloque_A.py`.
2. **Normalisation.** `blender -b --factory-startup --python normalizar_objetos.py`.
3. **Virtual capture.** `lanzar_captura.ps1` runs `captura_bloque_A.py` for each object (288 photographs with their EXR passes).
4. **Reconstruction, baking and measurements.** `procesar_capturados.ps1` runs `rc_objeto.py`, `bake_objeto.py` (tasks `gt sombreado RAW`) and `medir_objeto.py`.
5. **Generative condition.** `procesar_gen.ps1` runs `gen_objeto.py`, `rc_gen_objeto.py`, `bake_objeto.py` (task `GENREC1536`) and `medir_objeto.py`. `verificar_gen.py`, `verificar_gen_desplazamiento.py` and `verificar_resolucion_1536.py` check that the loss of features is not an artefact of the pipeline.
6. **Manual treatments.** `preparar_tratamientos_manuales.py` prepares the input textures and models; `normalizar_tratamientos.py`, `registro_presets_ss.py` and `relleno_para_sampler.py` handle the exports.
7. **Features and preservation index.** `python rasgos_objeto.py <id>`, `python ip_objeto.py <id> RAW SOMB GENREC1536 SS ATD`, `python ip_weber.py`, and `python sr_pendiente.py` for the slope of residual shading.
8. **Summary and analysis.** `python resumen_bloque_A.py RAW SOMB GENREC1536 SS ATD`, then the scripts in `analisis/`.

## Condition codes

| Code | In the paper | Condition |
|---|---|---|
| `GT` | true albedo | Reference albedo (original texture of the model) |
| `RAW` | RAW | Untreated photogrammetric texture |
| `SOMB` | SHD | Shadow-only reference: true albedo times exact shading |
| `GENREC1536` | GEN | Generative albedo, photo by photo (Marigold-IID-Lighting v1.1, processing resolution 1536) |
| `SS` | SS | Substance 3D Sampler, Delight filter |
| `ATD` | ATD | Agisoft Texture De-Lighter, stroke-guided |

Feature types in the tables: `relieve` = relief, `trazo` = line, `mancha` = stain, `detalle` = detail patch. Lightings: `difusa` = diffuse, `direccional` = directional, `sol` = solar.

## Licence

Code under the MIT licence (`LICENSE`). The source 3D models are from Smithsonian 3D, CC0; their records are listed in `bloque_A/catalogo.csv`.
