# Example orthomosaics and their outputs

Three small crops of the validation orthomosaics, with everything the plugin writes for each one. Use them to try the plugin without your own imagery, and to see what each output looks like before you run a full flight.

| Folder | Region | Size | Pixel | CRS | *M. flexuosa* | *E. precatoria* | *O. bataua* |
|---|---|---|---|---|---|---|---|
| [`loreto/`](loreto/) | Loreto | 1536 x 1536 px (51 m) | 3.35 cm | EPSG:32718 | 22 | 2 | 6 |
| [`madre_de_dios/`](madre_de_dios/) | Madre de Dios | 1536 x 1536 px (41 m) | 2.67 cm | EPSG:32719 | 12 | 3 | 3 |
| [`ucayali/`](ucayali/) | Ucayali | 1536 x 1536 px (50 m) | 3.22 cm | EPSG:32718 | 4 | 2 | 5 |

The counts are the crowns the plugin (v1.2.0 code) detects in each crop, as written in its `detected_individuals_report.csv`.

## Reproduce these outputs: the regression test

`scripts/verify_examples.py` runs the plugin on the three orthomosaics and compares what it writes with the outputs stored in these folders: crowns per species, cover in hectares, and the two rasters pixel by pixel. From the folder of the plugin, with the Python of QGIS:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\verify_examples.py
```

On Linux and macOS: `QT_QPA_PLATFORM=offscreen python3 scripts/verify_examples.py`. It prints, for each example, the stored and the reproduced values side by side, and ends with `REPRODUCED` when they agree. The new outputs stay in a folder it names, to open them in QGIS beside the stored ones. The isolated environment and the models must exist: **Palm dependencies** creates them, or `scripts/prepare_env.py` from the command line.

This is the regression test of the plugin: the same comparison runs with the automated tests (`test/regression/test_pipeline_regression.py`, one case per example, with the expected values in `test/regression/expected_example_*.json`), and the [Docker container](../docs/reproducibility.md#docker-container) runs it without installing anything else. See [Tests and reproducibility](../docs/reproducibility.md).

In each preview: the orthomosaic, the species coverage, and the individual crowns with their outline and centroid. Orange is *Mauritia flexuosa*, cyan *Euterpe precatoria*, magenta *Oenocarpus bataua*.

**Loreto**

![Loreto](../docs/images/examples/loreto_preview.jpg)

**Madre de Dios**

![Madre de Dios](../docs/images/examples/madre_de_dios_preview.jpg)

**Ucayali**

![Ucayali](../docs/images/examples/ucayali_preview.jpg)

## What is in each folder

| Step | File | Content |
|---|---|---|
| Input | `orthomosaic.tif` | The RGB crop given to the plugin |
| 1. Semantic segmentation | `detected_coverage.tif` | Cover per species: 1 *M. flexuosa*, 2 *E. precatoria*, 3 *O. bataua* |
| 2. Instance segmentation | `detected_individuals.tif` | Individual crowns: 15, 25 and 35 for the same species |
| 3. Vectorization | `detected_individuals_polygons.shp` | One polygon per crown, with species, area and coordinates |
| | `detected_individuals_centroids.shp` | One point per crown |
| | `detected_coverage_polygons.shp` | The cover as polygons |
| 4. Tables | `detected_individuals_attributes.csv` | The crown attribute table |
| | `detected_individuals_report.csv` | Crowns and cover in hectares per species, with a total |

## Run it yourself

1. Add `orthomosaic.tif` of one folder to QGIS.
2. Open **Processing Toolbox > PalmsCNN**, choose it as the input raster and choose an empty output folder.
3. Run with the default parameters and compare the report with the table above.

The step-by-step version, with the figures of each output, is in the manual: [Quick start](../docs/quickstart.md) and [Examples](../docs/examples.md). The previews are drawn from these files by `scripts/make_doc_figures.py`.

## Notes

- The crops are stored as JPEG-compressed GeoTIFFs to keep the repository small, and the outputs here were produced from these same files. A different GDAL build can decode a JPEG with small differences, so a crown at the limit may differ. The comparison allows one crown of difference per species, 2 % of the cover and 0.2 % of the pixels.
- The two output rasters were recompressed with DEFLATE; the plugin writes them uncompressed. The values are the same.
- The outer 64 px of a raster fall outside every window core and stay empty, which is visible on small crops like these.
- *Oenocarpus bataua* and especially *Euterpe precatoria* are under-detected; see [Accuracy and limitations](../docs/limitations.md).
