# Tests and reproducibility

## What is fixed

| | Where |
|---|---|
| Version | Each release is tagged in the repository and archived with a DOI (see [Citation](about.md)) |
| Models | Release [`v1.0`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/tag/v1.0), listed in `trained_models/model_manifest.txt` and verified by SHA-256 on download |
| Libraries | `requirements/lock-numpy1.txt` (QGIS 3.40) and `requirements/lock-numpy2.txt` (QGIS 3.44), installed automatically when QGIS ships Python 3.12 |
| Sample data | `example/`, with the expected outputs of each crop |
| Whole setup | `Dockerfile`: QGIS, libraries, models, sample data and tests in one container (see [Docker container](#docker-container)) |

| Model file | SHA-256 |
|---|---|
| `model_deeplabv3_segmentation_v1.onnx` | `3d384dad78b36adeb4b4b5b4b191e7c2bda5d91c9153948780c7fa0ce31ec9bd` |
| `model_dwt_instance_segmenetation_v1.onnx` | `e184b3ca942c2a0cc6117b8586342b715d161cf0beaac030122b5c5e6a676fe8` |

## Verify an installation

Run the plugin on `example/loreto/orthomosaic.tif` with the default parameters, as in the [quick start](quickstart.md). A correct installation reports 22 *Mauritia flexuosa*, 2 *Euterpe precatoria* and 6 *Oenocarpus bataua*. The full expected values are in `test/regression/expected_example_loreto.json`.

## Reproduce the examples with one command { #reproduce-the-examples }

`scripts/verify_examples.py` runs the plugin on the three example orthomosaics (Loreto, Madre de Dios and Ucayali) and compares what it writes with the outputs stored in `example/`: crowns per species, cover in hectares, and the two rasters pixel by pixel. From the folder of the plugin:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\verify_examples.py
```

On Linux and macOS: `QT_QPA_PLATFORM=offscreen python3 scripts/verify_examples.py`. It prints the stored and the reproduced values side by side and ends with `REPRODUCED` (exit code 0) when they agree, or `DIFFERENT` (exit code 1):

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

The new outputs stay in a folder the script names (or in the folder given as argument), to open them in QGIS beside the stored ones. The comparison allows one crown per species, 2 % of the cover and 0.2 % of the pixels, because the crops are JPEG-compressed and another GDAL build can decode them with small differences.

## Tests

The tests are in the `test/` folder of the repository. They are not part of the distributed plugin.

| Module | What it checks | Needs |
|---|---|---|
| `test/test_inference.py` | Core inference: scaling of the image, sliding window, blending, low-memory strips, the low-memory mode against the normal one, the NoData rule, crown separation, counts, and the two rasters written to disk | The isolated environment. No models and no imagery |
| `test/test_output_generation.py` | Output generation: polygons, centroids, attribute table, summary report, areas and coordinates; and the checks on the CRS, bands and pixel size of the input | QGIS only |
| `test/test_memory_plan.py` | The memory check before the run: switching to low-memory mode, and stopping with the reason when the run cannot fit | Nothing: the free memory is simulated |
| `test/test_init.py` | The mandatory fields of `metadata.txt` and the `LICENSE` file | QGIS only |
| `test/regression/test_pipeline_regression.py` | The whole algorithm on real imagery, against stored expected outputs | The isolated environment and the models |

The inference and output-generation tests build synthetic orthomosaics at run time, with crowns of known position, size and species, and replace the two models by stand-ins, so the expected rasters and counts are known exactly.

The regression test runs on the three example orthomosaics (`example/loreto`, `example/madre_de_dios` and `example/ucayali`), which are in the repository. It also runs on the larger reference orthomosaic `test3.tif` (2568 x 2493 px, 55 *Mauritia flexuosa*), distributed with the archived release, when `PALMS_TEST_RASTER` points to it.

Run them from the plugin folder with the Python of QGIS:

```bat
cd <plugin_dir>
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" -m unittest discover -s test -t . -v
```

The environment and the models are looked for in `trained_models/` of that folder, where **Prepare environment** creates them. From a source checkout, use the ones of an installed copy of the plugin:

```bat
set PALMS_ENV_DIR=<installed_plugin_dir>\trained_models
```

Tests whose requirements are missing are skipped, not failed. More detail is in [Developers](developers.md#tests).

## Running without the QGIS window

`scripts/run_headless.py` runs the same Processing algorithm from the command line. It uses the QGIS libraries but opens no window, so it can be used for batch work, on a server or inside a container:

```bat
set PALMS_ENV_DIR=<installed_plugin_dir>\trained_models
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\run_headless.py example\loreto\orthomosaic.tif out
```

It prints the log of the run and, at the end, the counts, the areas and the paths of the outputs as JSON. `--low-memory` processes the raster in strips.

`scripts/prepare_env.py` does from the command line what the **Prepare environment** button does: it creates the isolated environment, installs the pinned libraries, and downloads and verifies the models.

## Docker container

The `Dockerfile` of the repository builds a self-contained copy of the whole setup: QGIS 3.44.14 on Ubuntu 24.04 (the official `qgis/qgis:3.44.14-noble` image), the isolated environment with the pinned libraries, the two models verified by SHA-256, the sample data and the tests. Neither QGIS nor a display is needed on the host, only Docker.

```bash
git clone https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS.git
cd PalmsCNN-plugin-QGIS
docker build -t palmscnn .
docker run --rm palmscnn
```

The build needs Internet access and downloads about 1.5 GB; the image takes about 3.4 GB. `docker run` executes all the tests, including the whole workflow on the three examples, and ends with `OK (skipped=1)`: the skipped case is the larger reference raster, which is not in the repository.

To process your own orthomosaic, mount its folder:

```bash
docker run --rm -v /path/to/data:/data palmscnn \
    python3 scripts/run_headless.py /data/orthomosaic.tif /data/out
```

On the Loreto example the container gives the same result as Windows: 22 *Mauritia flexuosa*, 2 *Euterpe precatoria* and 6 *Oenocarpus bataua*, with the same areas.

## Regenerating the figures of this manual

The figures of the [examples](examples.md) are drawn from the files in `example/`:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\make_doc_figures.py
```
