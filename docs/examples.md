# Examples

The [`example/`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/tree/main/example) folder of the repository holds three small crops of the orthomosaics used to validate the plugin, one per region, with every file the plugin writes for each. Use them to try the plugin without imagery of your own, and to see what each output looks like before you process a whole flight.

| Site | Folder | Size | Pixel | CRS | *M. flexuosa* | *E. precatoria* | *O. bataua* |
|---|---|---|---|---|---|---|---|
| [Loreto](#loreto) | `example/loreto` | 1536 x 1536 px (51 m) | 3.35 cm | EPSG:32718 | 22 | 2 | 6 |
| [Madre de Dios](#madre-de-dios) | `example/madre_de_dios` | 1536 x 1536 px (41 m) | 2.67 cm | EPSG:32719 | 12 | 3 | 3 |
| [Ucayali](#ucayali) | `example/ucayali` | 1536 x 1536 px (50 m) | 3.22 cm | EPSG:32718 | 4 | 2 | 5 |

The counts are the crowns the plugin (version 1.2.0) detects in each crop, as written in its `detected_individuals_report.csv`.

In the figures, orange is *Mauritia flexuosa*, cyan *Euterpe precatoria* and magenta *Oenocarpus bataua*.

## Configuration

The three examples were run the same way:

| Parameter | Value |
|---|---|
| Ráster de entrada (*Input raster*) | `orthomosaic.tif` of the folder |
| Radio de ventana (*Window radius*) | 256 (default) |
| Radio interno de ventana (*Internal window radius*) | 192 (default) |
| Optimizar el uso de memoria (*Optimise memory use*) | off (default) |
| Carpeta de salida (*Output folder*) | an empty folder |

## Loreto

A dense stand of *Mauritia flexuosa* with a few *Oenocarpus bataua*. Touching crowns are separated one by one.

**Input**

![Loreto orthomosaic](images/examples/loreto_input.jpg){ width="420" }

**Results**

| Output | | Content |
|---|---|---|
| `detected_coverage.tif` | ![Cover](images/examples/loreto_coverage.jpg){ width="300" } | Cover per species |
| `detected_individuals.tif` | ![Crowns](images/examples/loreto_individuals.jpg){ width="300" } | Individual crowns |
| `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` | ![Polygons](images/examples/loreto_polygons.jpg){ width="300" } | One polygon and one point per crown |

| Species | Crowns | Cover (ha) |
|---|---|---|
| *Mauritia flexuosa* | 22 | 0.0908 |
| *Euterpe precatoria* | 2 | 0.0017 |
| *Oenocarpus bataua* | 6 | 0.0100 |
| Total | 30 | 0.1025 |

## Madre de Dios

A group of *Mauritia flexuosa* with the other two species around it, at a finer pixel size (2.67 cm).

**Input**

![Madre de Dios orthomosaic](images/examples/madre_de_dios_input.jpg){ width="420" }

**Results**

| Output | | Content |
|---|---|---|
| `detected_coverage.tif` | ![Cover](images/examples/madre_de_dios_coverage.jpg){ width="300" } | Cover per species |
| `detected_individuals.tif` | ![Crowns](images/examples/madre_de_dios_individuals.jpg){ width="300" } | Individual crowns |
| `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` | ![Polygons](images/examples/madre_de_dios_polygons.jpg){ width="300" } | One polygon and one point per crown |

| Species | Crowns | Cover (ha) |
|---|---|---|
| *Mauritia flexuosa* | 12 | 0.0385 |
| *Euterpe precatoria* | 3 | 0.0016 |
| *Oenocarpus bataua* | 3 | 0.0049 |
| Total | 18 | 0.0450 |

## Ucayali

Scattered palms of the three species among broadleaved trees.

**Input**

![Ucayali orthomosaic](images/examples/ucayali_input.jpg){ width="420" }

**Results**

| Output | | Content |
|---|---|---|
| `detected_coverage.tif` | ![Cover](images/examples/ucayali_coverage.jpg){ width="300" } | Cover per species |
| `detected_individuals.tif` | ![Crowns](images/examples/ucayali_individuals.jpg){ width="300" } | Individual crowns |
| `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` | ![Polygons](images/examples/ucayali_polygons.jpg){ width="300" } | One polygon and one point per crown |

| Species | Crowns | Cover (ha) |
|---|---|---|
| *Mauritia flexuosa* | 4 | 0.0182 |
| *Euterpe precatoria* | 2 | 0.0009 |
| *Oenocarpus bataua* | 5 | 0.0081 |
| Total | 11 | 0.0271 |

## Notes on the sample files

- The crops are stored as JPEG-compressed GeoTIFFs to keep the repository small, and the outputs in the folders were produced from these same files. Another GDAL build can decode a JPEG with small differences, so a crown at the limit of detection may differ.
- The two output rasters in the folders were recompressed with DEFLATE; the plugin writes them uncompressed. The values are the same.
- The outer 64 px of a raster stay empty, which is visible on crops as small as these.
