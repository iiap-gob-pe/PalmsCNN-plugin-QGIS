# Pruebas y reproducibilidad { #tests-and-reproducibility }

## Qué está fijado { #what-is-fixed }

| | Dónde |
|---|---|
| Versión | Cada versión publicada se etiqueta en el repositorio y se archiva con un DOI (consulte [Cita](about.md)) |
| Modelos | Versión [`v1.0`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/tag/v1.0), listados en `trained_models/model_manifest.txt` y verificados mediante SHA-256 al descargarse |
| Bibliotecas | `requirements/lock-numpy1.txt` (QGIS 3.40) y `requirements/lock-numpy2.txt` (QGIS 3.44), que se instalan automáticamente cuando QGIS incluye Python 3.12 |
| Datos de muestra | `example/`, con las salidas esperadas de cada recorte |
| Configuración completa | `Dockerfile`: QGIS, bibliotecas, modelos, datos de muestra y pruebas en un solo contenedor (consulte [Contenedor Docker](#docker-container)) |

| Archivo del modelo | SHA-256 |
|---|---|
| `model_deeplabv3_segmentation_v1.onnx` | `3d384dad78b36adeb4b4b5b4b191e7c2bda5d91c9153948780c7fa0ce31ec9bd` |
| `model_dwt_instance_segmenetation_v1.onnx` | `e184b3ca942c2a0cc6117b8586342b715d161cf0beaac030122b5c5e6a676fe8` |

## Verificar una instalación { #verify-an-installation }

Ejecute el complemento sobre `example/loreto/orthomosaic.tif` con los parámetros predeterminados, como en el [inicio rápido](quickstart.md). Una instalación correcta reporta 22 *Mauritia flexuosa*, 2 *Euterpe precatoria* y 6 *Oenocarpus bataua*. Los valores esperados completos están en `test/regression/expected_example_loreto.json`.

## Reproducir los ejemplos con un solo comando { #reproduce-the-examples }

`scripts/verify_examples.py` ejecuta el complemento sobre los tres ortomosaicos de ejemplo (Loreto, Madre de Dios y Ucayali) y compara lo que escribe con las salidas guardadas en `example/`: copas por especie, cobertura en hectáreas y los dos ráster píxel por píxel. Desde la carpeta del complemento:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\verify_examples.py
```

En Linux, con el Python del sistema que tiene el módulo `qgis`:

```bash
QT_QPA_PLATFORM=offscreen python3 scripts/verify_examples.py
```

En macOS, con el Python que está dentro de la aplicación QGIS, que además necesita los datos de PROJ y GDAL de la aplicación:

```bash
export PROJ_DATA=/Applications/QGIS.app/Contents/Resources/qgis/proj
export GDAL_DATA=/Applications/QGIS.app/Contents/Resources/qgis/gdal
QT_QPA_PLATFORM=offscreen /Applications/QGIS.app/Contents/MacOS/python scripts/verify_examples.py
```

El script importa el complemento por el nombre de su carpeta, así que la carpeta debe llamarse `deteccion_de_palmeras`, como cuando QGIS lo instala. Una copia del repositorio descargada de GitHub se llama `PalmsCNN-plugin-QGIS-<versión>`: cámbiele el nombre o cree un enlace con ese nombre. Si el complemento está instalado en QGIS, asigne a `PALMS_ENV_DIR` su carpeta `trained_models`, para que el script use el entorno y los modelos ya preparados (vea [Ejecución sin la ventana de QGIS](#running-without-the-qgis-window)).

Imprime los valores guardados y los reproducidos lado a lado y termina con `REPRODUCED` (código de salida 0) cuando coinciden, o con `DIFFERENT` (código de salida 1):

```text
example/loreto
                                 stored       reproduced
  Mauritia flexuosa       22  0.0908 ha    22  0.0908 ha  ok
  Euterpe precatoria       2  0.0017 ha     2  0.0017 ha  ok
  Oenocarpus bataua        6  0.0100 ha     6  0.0100 ha  ok
  detected_coverage.tif      0.0000 % of the pixels differ  ok
  detected_individuals.tif   0.0000 % of the pixels differ  ok
...
REPRODUCED
```

Las salidas nuevas quedan en una carpeta que el script indica (o en la carpeta que se le dé como argumento), para abrirlas en QGIS junto a las guardadas. La comparación admite una copa por especie, 2 % de la cobertura y 0.2 % de los píxeles, porque los recortes tienen compresión JPEG y otra compilación de GDAL puede decodificarlos con pequeñas diferencias.

### Resultados en cada plataforma { #results-on-each-platform }

La versión 1.2.0 reproduce las salidas guardadas de los tres ejemplos en los tres sistemas, con los mismos conteos, las mismas áreas y ningún píxel de diferencia en ninguno de los dos ráster. Estos resultados valen también para la versión 1.2.1, que solo cambia los textos de la ayuda y de la documentación y tiene el mismo código de detección:

| Sistema | QGIS | Resultado | Salida |
|---|---|---|---|
| Windows 10 Pro 22H2, x86_64 | 3.44.14 LTR | `REPRODUCED` | [verify_windows.txt](verification/verify_windows.txt) |
| Ubuntu 24.04.4 LTS, x86_64 (imagen Docker `qgis/qgis:3.44.14-noble`) | 3.44.14 | `REPRODUCED`; pasan las 28 pruebas | [verify_ubuntu.txt](verification/verify_ubuntu.txt) |
| macOS 26.6, arm64 (Apple M5) | 3.44.16 | `REPRODUCED`; el complemento también se ejecutó desde la interfaz sobre el ejemplo de Loreto: 22, 2 y 6 copas | [verify_macos.txt](verification/verify_macos.txt) |

## Pruebas { #tests }

Las pruebas están en la carpeta `test/` del repositorio. No forman parte del complemento distribuido.

| Módulo | Qué verifica | Requiere |
|---|---|---|
| `test/test_inference.py` | Inferencia central: escalado de la imagen, ventana deslizante, mezcla, franjas del modo de poca memoria, el modo de poca memoria frente al normal, la regla de NoData, separación de copas, conteos y los dos ráster escritos en disco | El entorno aislado. Ni modelos ni imágenes |
| `test/test_output_generation.py` | Generación de salidas: polígonos, centroides, tabla de atributos, reporte resumen, áreas y coordenadas; y las comprobaciones del SRC, las bandas y el tamaño de píxel de la entrada | Solo QGIS |
| `test/test_memory_plan.py` | La comprobación de memoria previa a la ejecución: el paso al modo de poca memoria y la parada con el motivo cuando la ejecución no cabe | Nada: la memoria libre se simula |
| `test/test_init.py` | Los campos obligatorios de `metadata.txt` y el archivo `LICENSE` | Solo QGIS |
| `test/regression/test_pipeline_regression.py` | El algoritmo completo sobre imágenes reales, comparado con las salidas esperadas almacenadas | El entorno aislado y los modelos |

Las pruebas de inferencia y de generación de salidas construyen ortomosaicos sintéticos en tiempo de ejecución, con copas de posición, tamaño y especie conocidos, y reemplazan los dos modelos por sustitutos, de modo que los ráster y los conteos esperados se conocen con exactitud.

La prueba de regresión se ejecuta sobre los tres ortomosaicos de ejemplo (`example/loreto`, `example/madre_de_dios` y `example/ucayali`), que están en el repositorio.

Ejecútelas desde la carpeta del complemento con el Python de QGIS:

```bat
cd <plugin_dir>
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" -m unittest discover -s test -t . -v
```

El entorno y los modelos se buscan en `trained_models/` de esa carpeta, donde **Preparar entorno** los crea. Desde una copia de trabajo del código fuente, use los de una copia instalada del complemento:

```bat
set PALMS_ENV_DIR=<installed_plugin_dir>\trained_models
```

Las pruebas cuyos requisitos faltan se omiten, no fallan. Hay más detalle en [Desarrolladores](developers.md#tests).

## Rendimiento { #benchmark }

Tiempo de ejecución y memoria máxima de la v1.2.0, medidos con [`scripts/benchmark.py`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/scripts/benchmark.py) el 21 de diciembre de 2026. Valen también para la v1.2.1, que solo cambia textos y tiene el mismo código de detección.

| | |
|---|---|
| Equipo | Portátil, Intel Core i9-13980HX (24 núcleos, 32 hilos), 16 GB de RAM |
| Software | Windows 11 (build 26300), QGIS 3.44.5, complemento v1.2.0, parámetros predeterminados |
| Procesador usado | Solo CPU: la inferencia se ejecuta con `CPUExecutionProvider` de ONNX Runtime, por lo que la GPU del equipo no se usó |
| Entrada | 27 recortes de un ortomosaico a 4,47 cm/píxel, 3 bandas, 8 bits: nueve tamaños, tres recortes distintos de cada tamaño |
| Repeticiones | Una ejecución por recorte. La variabilidad informada es entre los tres recortes de cada tamaño |

| Megapíxeles | Archivo (GB) | Completados | Tiempo, media ± DE (min) | RAM máxima (GB) |
|---|---|---|---|---|
| 6–10 | 0,02–0,03 | 3/3 | 1,1 ± 0,2 | 1,8–1,9 |
| 17–22 | 0,05–0,06 | 3/3 | 2,6 ± 0,3 | 2,1–2,2 |
| 27–48 | 0,08–0,14 | 3/3 | 4,9 ± 1,3 | 2,6–3,5 |
| 58–109 | 0,17–0,31 | 3/3 | 10,8 ± 3,0 | 3,7–4,2 |
| 184–237 | 0,53–0,68 | 3/3 | 26,7 ± 4,1 | 3,5–3,8 |
| 271–434 | 0,77–1,24 | 3/3 | 47,6 ± 11,4 | 3,9 |
| 519–683 | 1,48–1,95 | 3/3 | 83,4 ± 17,6 | 3,6–3,8 |
| 908–1852 | 2,60–5,30 | 0/6 | — | — |

- **El tiempo** es proporcional al tamaño del ráster, incluidos los márgenes sin datos: 0,135 min por megapíxel (R² = 0,994, 21 ejecuciones).
- **La memoria** se mantiene por debajo de 4,2 GB sea cual sea el tamaño, porque el complemento comprueba la memoria antes de ejecutar y procesa el ráster por partes cuando no cabe entero.
- **El ráster más grande** procesado con 16 GB de RAM tiene 683 megapíxeles (un archivo de 1,95 GB). Los seis rásteres mayores fueron detenidos por la comprobación de memoria en menos de un minuto, con un mensaje, antes de procesar nada.

Cada ejecución, con sus dimensiones, tiempo, memoria máxima y conteo de copas, está en [`runs_v1.2.0_windows.csv`](benchmark/runs_v1.2.0_windows.csv), y el equipo en [`machine_v1.2.0_windows.json`](benchmark/machine_v1.2.0_windows.json). Para medir en otro equipo:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\benchmark.py --output runs.csv DATA\*.tif
```

## Ejecución sin la ventana de QGIS { #running-without-the-qgis-window }

`scripts/run_headless.py` ejecuta el mismo algoritmo de Processing desde la línea de comandos. Usa las bibliotecas de QGIS, pero no abre ninguna ventana, por lo que puede emplearse para trabajo por lotes, en un servidor o dentro de un contenedor:

```bat
set PALMS_ENV_DIR=<installed_plugin_dir>\trained_models
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\run_headless.py example\loreto\orthomosaic.tif out
```

Imprime el registro de la ejecución y, al final, los conteos, las áreas y las rutas de las salidas en formato JSON. `--low-memory` procesa el ráster por franjas.

`scripts/prepare_env.py` hace desde la línea de comandos lo mismo que el botón **Preparar entorno**: crea el entorno aislado, instala las bibliotecas con versiones fijadas, y descarga y verifica los modelos.

## Contenedor Docker { #docker-container }

El `Dockerfile` del repositorio construye una copia autocontenida de toda la configuración: QGIS 3.44.14 sobre Ubuntu 24.04 (la imagen oficial `qgis/qgis:3.44.14-noble`), el entorno aislado con las bibliotecas con versiones fijadas, los dos modelos verificados mediante SHA-256, los datos de muestra y las pruebas. En el equipo anfitrión no se necesita QGIS ni una pantalla, solo Docker.

```bash
git clone https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS.git
cd PalmsCNN-plugin-QGIS
docker build -t palmscnn .
docker run --rm palmscnn
```

La construcción requiere acceso a Internet y descarga alrededor de 1.5 GB; la imagen ocupa alrededor de 3.4 GB. `docker run` ejecuta todas las pruebas, incluido el flujo de trabajo completo sobre los tres ejemplos, y termina con `OK`.

Para procesar su propio ortomosaico, monte su carpeta:

```bash
docker run --rm -v /path/to/data:/data palmscnn \
    python3 scripts/run_headless.py /data/orthomosaic.tif /data/out
```

En el ejemplo de Loreto, el contenedor da el mismo resultado que Windows: 22 *Mauritia flexuosa*, 2 *Euterpe precatoria* y 6 *Oenocarpus bataua*, con las mismas áreas.

## Regeneración de las figuras de este manual { #regenerating-the-figures-of-this-manual }

Las figuras de los [ejemplos](examples.md) se dibujan a partir de los archivos de `example/`:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\make_doc_figures.py
```
