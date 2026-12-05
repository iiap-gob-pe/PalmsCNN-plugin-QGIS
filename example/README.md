# Example orthomosaics and their outputs

Three small crops of the validation orthomosaics, with everything the plugin writes for each one. Use them to try the plugin without your own imagery, and to see what each output looks like before you run a full flight.

| Folder | Region | Size | Pixel | CRS | *M. flexuosa* | *E. precatoria* | *O. bataua* |
|---|---|---|---|---|---|---|---|
| [`loreto/`](loreto/) | Loreto | 1536 x 1536 px (51 m) | 3.35 cm | EPSG:32718 | 22 | 2 | 6 |
| [`madre_de_dios/`](madre_de_dios/) | Madre de Dios | 1536 x 1536 px (41 m) | 2.67 cm | EPSG:32719 | 12 | 3 | 3 |
| [`ucayali/`](ucayali/) | Ucayali | 1536 x 1536 px (50 m) | 3.22 cm | EPSG:32718 | 4 | 2 | 5 |

The counts are the crowns the plugin (v1.2.0 code) detects in each crop, as written in its `detected_individuals_report.csv`.

In each preview: the orthomosaic, the species coverage, and the individual crowns with their outline and centroid. Orange is *Mauritia flexuosa*, cyan *Euterpe precatoria*, magenta *Oenocarpus bataua*.

**Loreto**

![Loreto](loreto/preview.jpg)

**Madre de Dios**

![Madre de Dios](madre_de_dios/preview.jpg)

**Ucayali**

![Ucayali](ucayali/preview.jpg)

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
| | `preview.jpg` | The picture above; not written by the plugin |

## Run it yourself

1. Add `orthomosaic.tif` of one folder to QGIS.
2. Open **Processing Toolbox > PalmsCNN**, choose it as the input raster and choose an empty output folder.
3. Run with the default parameters and compare the report with the table above.

## Notes

- The crops are stored as JPEG-compressed GeoTIFFs to keep the repository small, and the outputs here were produced from these same files. A different GDAL build can decode a JPEG with small differences, so a crown at the limit may differ. For an exact check of an installation use the reference orthomosaic described in the main README, *Verify your installation*.
- The two output rasters were recompressed with DEFLATE; the plugin writes them uncompressed. The values are the same.
- The outer 64 px of a raster fall outside every window core and stay empty, which is visible on small crops like these.
- *Oenocarpus bataua* and especially *Euterpe precatoria* are under-detected; see *Limitations* in the main README.
