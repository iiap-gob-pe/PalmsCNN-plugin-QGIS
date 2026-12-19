# Quick start

This page runs the plugin on a sample orthomosaic and checks the result. It doubles as the test of a new installation: if you get the numbers below, the plugin, the environment and the models all work.

You need the plugin installed and the environment prepared: see [Installation](installation.md).

## 1. Get the sample data

Download the [`example/loreto`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/tree/main/example/loreto) folder of the repository, or the whole repository as a ZIP (**Code > Download ZIP** on GitHub). You need `orthomosaic.tif`: a 1536 x 1536 px crop (51 m across) of an orthomosaic from Loreto, at 3.35 cm/pixel, in EPSG:32718.

## 2. Load the orthomosaic

Drag `orthomosaic.tif` into QGIS, or use **Layer > Add Layer > Add Raster Layer**.

![The sample orthomosaic](images/examples/loreto_input.jpg){ width="420" }

## 3. Open the algorithm

Click the palm icon in the toolbar, or open **Processing > Toolbox** and double-click **PalmsCNN - Palm Tree Detection RPAs**.

![The algorithm dialog](images/ui_algorithm.png)

## 4. Set the parameters

1. **Ráster de entrada** (*Input raster*): choose `orthomosaic`.
2. **Carpeta de salida** (*Output folder*): click **…** and choose an empty folder. Every output is written there.
3. Leave the other parameters as they are.

## 5. Run

Click **Run**. The **Log** tab shows the progress of each stage and, at the end, the summary:

```text
RESULTADOS DE LA DETECCIÓN DE PALMERAS
Mauritia flexuosa: 22 individuos, área: 0.09 ha
Euterpe precatoria: 2 individuos, área: 0.00 ha
Oenocarpus bataua: 6 individuos, área: 0.01 ha
TOTAL DETECTADO: 30 palmeras
```

A correct installation reports **22 *Mauritia flexuosa*, 2 *Euterpe precatoria* and 6 *Oenocarpus bataua***. The crop is stored as a JPEG-compressed GeoTIFF, which another GDAL build can decode with small differences, so one crown more or less in a species is still a correct result.

## 6. Look at the results

The layers are added to the map when the run finishes:

| Species cover | Individual crowns | Polygons and centroids |
|---|---|---|
| ![Cover](images/examples/loreto_coverage.jpg) | ![Crowns](images/examples/loreto_individuals.jpg) | ![Polygons](images/examples/loreto_polygons.jpg) |
| `detected_coverage.tif` | `detected_individuals.tif` | `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` |

Open `detected_individuals_report.csv` in the output folder for the counts and the hectares per species, and compare your files with the ones in `example/loreto`.

!!! tip
    In `detected_individuals.tif` all the crowns of a species have the same value, so painted in one colour neighbouring crowns look joined. Use the polygon layer to see them apart.

## Next

- What each output and field means: [Input, parameters and outputs](usage.md).
- What your own imagery needs: [Input raster](usage.md#input-raster).
- The other two sample sites: [Examples](examples.md).
