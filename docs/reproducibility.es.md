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

En Linux y macOS: `QT_QPA_PLATFORM=offscreen python3 scripts/verify_examples.py`. Imprime los valores guardados y los reproducidos lado a lado y termina con `REPRODUCED` (código de salida 0) cuando coinciden, o con `DIFFERENT` (código de salida 1):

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

La prueba de regresión se ejecuta sobre los tres ortomosaicos de ejemplo (`example/loreto`, `example/madre_de_dios` y `example/ucayali`), que están en el repositorio. También se ejecuta sobre el ortomosaico de referencia más grande `test3.tif` (2568 x 2493 px, 55 *Mauritia flexuosa*), distribuido con la versión archivada, cuando `PALMS_TEST_RASTER` apunta a él.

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

La construcción requiere acceso a Internet y descarga alrededor de 1.5 GB; la imagen ocupa alrededor de 3.4 GB. `docker run` ejecuta todas las pruebas, incluido el flujo de trabajo completo sobre los tres ejemplos, y termina con `OK (skipped=1)`: el caso omitido es el ráster de referencia más grande, que no está en el repositorio.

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
