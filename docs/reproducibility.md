# Tests and reproducibility

## What is fixed

| | Where |
|---|---|
| Version | Each release is tagged in the repository and archived with a DOI (see [Citation](about.md)) |
| Models | Release [`v1.0`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/tag/v1.0), listed in `trained_models/model_manifest.txt` and verified by SHA-256 on download |
| Libraries | `requirements/lock-numpy1.txt` (QGIS 3.40) and `requirements/lock-numpy2.txt` (QGIS 3.44), installed automatically when QGIS ships Python 3.12 |
| Sample data | `example/`, with the expected outputs of each crop |

| Model file | SHA-256 |
|---|---|
| `model_deeplabv3_segmentation_v1.onnx` | `3d384dad78b36adeb4b4b5b4b191e7c2bda5d91c9153948780c7fa0ce31ec9bd` |
| `model_dwt_instance_segmenetation_v1.onnx` | `e184b3ca942c2a0cc6117b8586342b715d161cf0beaac030122b5c5e6a676fe8` |

## Verify an installation

Run the plugin on `example/loreto/orthomosaic.tif` with the default parameters, as in the [quick start](quickstart.md). A correct installation reports 22 *Mauritia flexuosa*, 2 *Euterpe precatoria* and 6 *Oenocarpus bataua*. The full expected values are in `test/regression/expected_example_loreto.json`.

## Tests

The tests are in the `test/` folder of the repository. They are not part of the distributed plugin.

| Module | What it checks | Needs |
|---|---|---|
| `test/test_inference.py` | Core inference: scaling of the image, sliding window, blending, low-memory strips, the NoData rule, crown separation, counts, and the two rasters written to disk | The isolated environment. No models and no imagery |
| `test/test_output_generation.py` | Output generation: polygons, centroids, attribute table, summary report, areas and coordinates; and the checks on the CRS, bands and pixel size of the input | QGIS only |
| `test/test_init.py` | The mandatory fields of `metadata.txt` and the `LICENSE` file | QGIS only |
| `test/regression/test_pipeline_regression.py` | The whole algorithm on real imagery, against stored expected outputs | The isolated environment and the models |

The inference and output-generation tests build synthetic orthomosaics at run time, with crowns of known position, size and species, and replace the two models by stand-ins, so the expected rasters and counts are known exactly.

The regression test runs on `example/loreto/orthomosaic.tif`, which is in the repository. It also runs on the larger reference orthomosaic `test3.tif` (2568 x 2493 px, 55 *Mauritia flexuosa*), distributed with the archived release, when `PALMS_TEST_RASTER` points to it.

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

## Regenerating the figures of this manual

The figures of the [examples](examples.md) are drawn from the files in `example/`:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\make_doc_figures.py
```
