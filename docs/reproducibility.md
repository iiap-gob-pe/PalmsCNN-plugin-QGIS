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

On Linux, with the Python of the system that has the `qgis` module:

```bash
QT_QPA_PLATFORM=offscreen python3 scripts/verify_examples.py
```

On macOS, with the Python inside the QGIS application, which also needs the PROJ and GDAL data of the application:

```bash
export PROJ_DATA=/Applications/QGIS.app/Contents/Resources/qgis/proj
export GDAL_DATA=/Applications/QGIS.app/Contents/Resources/qgis/gdal
QT_QPA_PLATFORM=offscreen /Applications/QGIS.app/Contents/MacOS/python scripts/verify_examples.py
```

The script imports the plugin by the name of its folder, so the folder must be called `deteccion_de_palmeras`, as when QGIS installs it. A copy of the repository downloaded from GitHub is called `PalmsCNN-plugin-QGIS-<version>`: rename it or make a link with that name. If the plugin was installed in QGIS, set `PALMS_ENV_DIR` to its `trained_models` folder, so that the script uses the environment and models already prepared (see [Running without the QGIS window](#running-without-the-qgis-window)).

It prints the stored and the reproduced values side by side and ends with `REPRODUCED` (exit code 0) when they agree, or `DIFFERENT` (exit code 1):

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

### Results on each platform { #results-on-each-platform }

Version 1.2.0 reproduces the stored outputs of the three examples on the three systems, with the same counts, the same areas and no pixel of difference in either raster. These results also hold for version 1.2.1, which changes only the texts of the help and the documentation and has the same detection code:

| System | QGIS | Result | Output |
|---|---|---|---|
| Windows 10 Pro 22H2, x86_64 | 3.44.14 LTR | `REPRODUCED` | [verify_windows.txt](verification/verify_windows.txt) |
| Ubuntu 24.04.4 LTS, x86_64 (Docker image `qgis/qgis:3.44.14-noble`) | 3.44.14 | `REPRODUCED`; the 28 tests pass | [verify_ubuntu.txt](verification/verify_ubuntu.txt) |
| macOS 26.6, arm64 (Apple M5) | 3.44.16 | `REPRODUCED`; the plugin also ran from the interface on the Loreto example: 22, 2 and 6 crowns | [verify_macos.txt](verification/verify_macos.txt) |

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

The regression test runs on the three example orthomosaics (`example/loreto`, `example/madre_de_dios` and `example/ucayali`), which are in the repository.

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

## Benchmark { #benchmark }

Run time and peak memory of v1.2.0, measured with [`scripts/benchmark.py`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/scripts/benchmark.py) on 21 December 2026. They also hold for v1.2.1, which changes only texts and has the same detection code.

| | |
|---|---|
| Machine | Laptop, Intel Core i9-13980HX (24 cores, 32 threads), 16 GB RAM |
| Software | Windows 11 (build 26300), QGIS 3.44.5, plugin v1.2.0, default parameters |
| Processor used | CPU only: inference runs on ONNX Runtime's `CPUExecutionProvider`, so the GPU of the machine was not used |
| Input | 27 crops of one orthomosaic at 4.47 cm/pixel, 3 bands, 8 bits: nine sizes, three different crops of each size |
| Repetitions | One run per crop. The variability reported is between the three crops of each size |

| Megapixels | File (GB) | Completed | Time, mean ± SD (min) | Peak RAM (GB) |
|---|---|---|---|---|
| 6–10 | 0.02–0.03 | 3/3 | 1.1 ± 0.2 | 1.8–1.9 |
| 17–22 | 0.05–0.06 | 3/3 | 2.6 ± 0.3 | 2.1–2.2 |
| 27–48 | 0.08–0.14 | 3/3 | 4.9 ± 1.3 | 2.6–3.5 |
| 58–109 | 0.17–0.31 | 3/3 | 10.8 ± 3.0 | 3.7–4.2 |
| 184–237 | 0.53–0.68 | 3/3 | 26.7 ± 4.1 | 3.5–3.8 |
| 271–434 | 0.77–1.24 | 3/3 | 47.6 ± 11.4 | 3.9 |
| 519–683 | 1.48–1.95 | 3/3 | 83.4 ± 17.6 | 3.6–3.8 |
| 908–1852 | 2.60–5.30 | 0/6 | — | — |

- **Time** is proportional to the size of the raster, NoData margins included: 0.135 min per megapixel (R² = 0.994, 21 runs).
- **Memory** stays below 4.2 GB whatever the size, because the plugin checks the memory before the run and processes the raster in parts when the whole of it does not fit.
- **Largest raster** processed with 16 GB of RAM: 683 megapixels (a 1.95 GB file). The six larger rasters were stopped by the memory check within a minute, with a message, before any processing.

Every run, with its dimensions, time, peak memory and crown counts, is in [`runs_v1.2.0_windows.csv`](benchmark/runs_v1.2.0_windows.csv), and the machine in [`machine_v1.2.0_windows.json`](benchmark/machine_v1.2.0_windows.json). To measure on another machine:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\benchmark.py --output runs.csv DATA\*.tif
```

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

The build needs Internet access and downloads about 1.5 GB; the image takes about 3.4 GB. `docker run` executes all the tests, including the whole workflow on the three examples, and ends with `OK`.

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
