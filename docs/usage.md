# Input, parameters and outputs

!!! note
    The interface and the messages of the plugin follow the language of QGIS: Spanish when QGIS runs in Spanish, English in any other language. This page quotes the English interface; the Spanish version of the manual quotes the Spanish one.

## Input raster

An RGB orthomosaic (`.tif`) acquired with an RPA.

| Property | Requirement | If it is not met |
|---|---|---|
| Bands | 3 or more; the first three are read as red, green and blue | The run stops |
| Coordinate reference system | Projected, in metres: the UTM zone of the flight | The run stops |
| Pixel size | 1 to 5 cm. The models were trained on mosaics of about 1 to 5 cm | The run continues with a warning |
| Values | 8-bit (0 to 255). A raster with higher values is divided by its own maximum | |

- **The plugin does not reproject.** Crown areas and coordinates are computed in the units of the raster, so a raster with no CRS or in degrees is rejected instead of producing numbers that look like metres and are not. Reproject it first with **Raster > Projections > Warp (Reproject)**.
- **NoData:** pixels equal to the NoData value of band 1, and pixels whose first band is 0, are left unclassified.
- **Edges:** the outer 64 px of the raster fall outside every window core and stay empty. A crown cut by the edge of the raster is kept with its visible part only.

## Parameters

![The algorithm dialog](images/ui_algorithm.png)

| Parameter | Default | What it does |
|---|---|---|
| **Input raster** | | The orthomosaic |
| **Window radius** | 256 | Half the side of the sliding window, in pixels: 512 px windows, the size the model was trained with |
| **Internal window radius** | 192 | Half the side of the part of each window that is kept: 384 px, so neighbouring windows overlap by 128 px. 0 means automatic, 75 % of the window radius |
| **Optimise memory use** | off | Processes the raster in strips, and the crowns one patch at a time, instead of holding it whole in memory. Slower. The plugin turns it on by itself when the whole raster does not fit in the free memory. The result is the same |
| **Language of the output fields** | Spanish | Names of the crown fields and of the report columns: Spanish (`CLASE`, `ESPECIE`...) or English (`CLASS`, `SPECIES`...). The values and the file names do not change |
| **Output folder** | | Where every output is written, with fixed names |

The raster never enters the models whole: it is read in overlapping windows, and the predictions of overlapping windows are combined by score, so no seams appear between them. Before any model runs, the log reports the number of windows and the memory each batch needs, and warns if that is likely to be too much.

**Memory check.** Before processing, the plugin estimates the memory the run needs and compares it with what the computer has free. If the whole raster does not fit, it switches to *Optimise memory use* by itself and says so in the log. If not even a strip fits, or the output folder does not have room for the files of the run, it stops there with the reason, instead of running the computer out of memory. In low-memory mode the intermediate rasters are kept in temporary files (`palms_*.tmp`) in the output folder and removed at the end, so the folder needs free space of about 12 bytes per pixel of the orthomosaic. The memory then depends on the largest continuous patch of palms, not on the size of the orthomosaic. The log reports the peak memory after each stage (*Peak memory after ...*).

Leave the window parameters at their defaults unless you have a reason to change them.

## Outputs

All are written to the output folder. The rasters and the vector layers are also added to the map.

| File | Content |
|---|---|
| `detected_coverage.tif` | Species cover. Byte, NoData 0. 0 background, 1 *M. flexuosa*, 2 *E. precatoria*, 3 *O. bataua* |
| `detected_individuals.tif` | Individual crowns. Float32, NoData 0. 15 *M. flexuosa*, 25 *E. precatoria*, 35 *O. bataua*. Each connected group of pixels is one crown |
| `detected_individuals_polygons.shp` | One polygon per crown |
| `detected_individuals_centroids.shp` | One point per crown, with the same attributes |
| `detected_individuals_attributes.csv` | The crown attribute table |
| `detected_individuals_report.csv` | Summary per species, with a TOTAL row |
| `detected_coverage_polygons.shp` | The cover as polygons, one per patch of a species |

| Cover | Crowns | Polygons and centroids |
|---|---|---|
| ![Cover](images/examples/madre_de_dios_coverage.jpg) | ![Crowns](images/examples/madre_de_dios_individuals.jpg) | ![Polygons](images/examples/madre_de_dios_polygons.jpg) |

!!! note "Colours in QGIS"
    The colours in the figures were added for this page. The plugin writes `detected_coverage.tif` and `detected_individuals.tif` as single-band rasters without a style, so QGIS shows them in greyscale. To colour them, open **Layer Properties → Symbology**, choose **Paletted/Unique values** and click **Classify**: the values are 1, 2 and 3 in the cover raster and 15, 25 and 35 in the crowns raster (*M. flexuosa*, *E. precatoria* and *O. bataua*).

### Crown attributes

In `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` and `detected_individuals_attributes.csv`:

| Field | Meaning |
|---|---|
| `ID` | Sequential crown number |
| `CLASE` | Species code: 1, 2 or 3 |
| `ESPECIE` | Species name |
| `ÁREA(m2)` | Crown area in m² |
| `UTM(ESTE)`, `UTM(NORTE)` | Coordinates of the centroid, in the CRS of the input raster |

With **Language of the output fields** set to English, the fields are `ID`, `CLASS`, `SPECIES`, `AREA(m2)`, `UTM(EAST)` and `UTM(NORTH)`, and the report columns `SPECIES`, `NUMBER OF INDIVIDUALS` and `TOTAL AREA(ha)`.

```text
ID,CLASE,ESPECIE,ÁREA(m2),UTM(ESTE),UTM(NORTE)
1,2,Euterpe precatoria,6.245712748746882,487019.89081326843,9121334.448998269
2,3,Oenocarpus bataua,8.355266121201566,487061.41516609566,9121331.065904217
3,1,Mauritia flexuosa,22.373371587608744,487025.6864877343,9121328.618063688
```

### Summary report

`detected_individuals_report.csv` has one row per species and a total:

```text
ESPECIE,CANTIDAD DE INDIVIDUOS,AREA TOTAL(ha)
Mauritia flexuosa,22,0.0908
Euterpe precatoria,2,0.0017
Oenocarpus bataua,6,0.01
TOTAL,30,0.1025
```

- `CANTIDAD DE INDIVIDUOS` is the number of crown polygons, so the report always matches the attribute table.
- `AREA TOTAL(ha)` is the area of the cover polygons, in hectares, with four decimals (0.0001 ha is 1 m²).

### Reading the areas

The two areas measure different things:

- **Crown area** (`ÁREA(m2)`) is the area of each crown as the second model delineates it. Touching crowns are cut apart at their narrowest point and nothing is grown afterwards, so it is smaller than the full canopy footprint of the palm.
- **Cover area** (in the report) comes from the cover layer. It is the more reliable measure of how much ground a species covers, above all in dense stands.

The counts and the areas per species are also returned as outputs of the algorithm, so they can be chained in a Processing model.

## Running without the QGIS window

The same algorithm can be run from the command line, for batch work or on a server:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\run_headless.py orthomosaic.tif output_folder
```

See [Tests and reproducibility](reproducibility.md#running-without-the-qgis-window).
