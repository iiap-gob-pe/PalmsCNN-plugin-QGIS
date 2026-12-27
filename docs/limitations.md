# Accuracy and limitations

## Validation

The plugin was evaluated on three orthomosaics of about 1.8 ha, in Madre de Dios and Loreto (palm swamp) and Ucayali (*terra firme*), none of them used to train the models, against palm crowns delineated by hand. These are the results of the article (Tables 3 and 4), obtained with version 1.2.0. Version 1.2.1 changes only texts and gives the same outputs.

### Detection and species: cover layer, by points

Points of the enriched sample on each orthomosaic (975, 909 and 790), drawn by class from the 3 m validation grid after points were moved by hand onto the crowns of the less common palms, compared with the cover layer `detected_coverage.tif`:

| Species | Precision | Recall |
|---|---|---|
| *Mauritia flexuosa* | 0.98–1.00 | 0.78–0.89 |
| *Oenocarpus bataua* | 0.91–0.96 | 0.42–0.61 |
| *Euterpe precatoria* | 0.75–1.00 | 0.06–0.24 |

Precision is the share of what the plugin marks as a species that really is that species. Recall is the share of that species the plugin finds.

### Counting and crown outlines: crown layer, crown by crown

Each predicted crown (`detected_individuals_polygons.shp`) was paired with at most one crown drawn by hand. A pair counts when the centroid of the prediction falls inside the reference crown and at least half of the prediction overlaps it.

| Species | Precision | Recall | F1 |
|---|---|---|---|
| *Mauritia flexuosa* | 0.80–0.95 | 0.90–0.95 | 0.87–0.95 |
| *Oenocarpus bataua* | 0.29–0.92 | 0.57–0.80 | 0.42–0.81 |
| *Euterpe precatoria* | 0.97–1.00 | 0.17–0.50 | 0.30–0.67 |

- **Crown outlines are deliberately small.** The mean IoU of matched crowns was 0.52–0.60. A predicted crown lies 93–97 % inside its reference crown but covers only 53–64 % of it. Before touching crowns are cut apart, the post-processing thins them so that neighbours separate and are counted, and they are not grown back afterwards.
- **Crown area is therefore underestimated.** The `ÁREA(m2)` of a crown was 6.6–9.1 m² smaller than the reference crown on average (29–39 %), with an RMSE of 8.2–10.5 m².
- **Total cover is read from the cover layer.** Over the whole of each orthomosaic, the cover layer was within −20 % to +5 % of the total area of the reference crowns (−6 % to +9 % for *M. flexuosa*). The sum of the crown polygons fell 22–46 % short. Use the hectares of the report, which come from the cover layer, for the area a species covers, and read individual crown areas as underestimates, or correct them with field data.

## What this means for your results

- ***Mauritia flexuosa*:** suitable for operational counts.
- ***Oenocarpus bataua*:** what is detected is almost always correct, but about half of the crowns are missed.
- ***Euterpe precatoria*:** most crowns are missed.

Treat the counts of *O. bataua* and *E. precatoria* as **minimum values**, and calibrate them with field data before using them in an inventory.

## Other limits

- **Resolution.** The models were trained on mosaics flown at 60 to 150 m, about 1 to 5 cm/pixel, with zoom augmentation (0.8 to 1.2) to simulate other flying heights (Tagle Casapia et al., 2025), and the post-processing was tuned at about 4.5 cm. Results at other resolutions within the supported 1 to 5 cm are less tested. Outside that range the run warns: expect missed or merged crowns. A finer orthomosaic can be resampled to about 4 cm, by averaging; a coarser one cannot be fixed by resampling, since a finer pixel does not bring the detail back, and needs a lower flight.
- **Crown area.** A crown is written at the size the model gives it, which is smaller than its full canopy footprint. For cover, use the hectares of the report, which come from the cover layer. See [Reading the areas](usage.md#reading-the-areas).
- **Edges.** The outer 64 px of the raster stay empty, and a crown cut by the edge is kept with its visible part only. Leave a margin around the area you need.
- **Imagery.** The plugin was validated on orthomosaics of the Peruvian Amazon. Other regions, and palm species other than these three, are untested.
- **Versions.** Versions 1.0.1 to 1.1.0 preprocessed the imagery differently from the validated version and detected fewer *O. bataua* and *E. precatoria*. Use 1.2.0 or later.
- **Platforms.** Tested on Windows, on Linux (Ubuntu 24.04, in a container without a display) and on macOS 26.6 (Apple Silicon, QGIS 3.44.16). Macs with an Intel processor have not been tested.
