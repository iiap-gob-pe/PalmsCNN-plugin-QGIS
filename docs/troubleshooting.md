# Troubleshooting

Find the message you see, or the symptom, in the sections below. If the problem is not here, [open an issue](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues) and attach the log (see [Reporting a problem](#reporting-a-problem)).

## Installing the plugin

**The plugin does not appear in the plugin manager.**
It needs QGIS 3.40 or later. Check the version in **Help > About**.

**The plugin is installed but there is no palm icon and nothing in the Processing Toolbox.**
Open **Plugins > Manage and Install Plugins > Installed** and tick the plugin. If it shows an error when loading, open **View > Panels > Log Messages** and read the **Python** tab.

## Installing the environment

**"Could not create the environment. Check the log above."**
Read the last lines of the log in the dependencies dialog. The usual causes:

| What the log shows | Cause | What to do |
|---|---|---|
| Connection, timeout or SSL errors while installing or downloading | No Internet access, or a proxy or firewall blocks `pypi.org` or `github.com` | Connect to an open network and click **Prepare environment** again. On an institutional network, ask for those two sites to be allowed |
| `Permission denied` or `Access is denied` | The plugin folder cannot be written to, or an antivirus blocks the new files | Check that your user can write to the QGIS profile folder; close other QGIS windows; try again |
| `[could not start: ...python.exe]` | The Python of QGIS was not found | Reinstall QGIS with the official installer |
| `No module named ensurepip` (Linux) | Debian and Ubuntu ship that part of Python as a separate package | `sudo apt install python3-venv`, then **Prepare environment** again |
| `No matching distribution found` | The Python of this QGIS has no prebuilt package for a library | Use one of the [tested QGIS versions](installation.md#requirements) |

After fixing the cause, click **Prepare environment** again to finish an incomplete environment.

**"Environment detected, but the models are missing."**
The download of the models did not finish. Click **Prepare environment**: only the model step is repeated.

**A model fails verification.**
The downloaded file does not match its published SHA-256, usually because the download was cut. Click **Prepare environment** again. If it keeps failing, delete the `.onnx` files in the `trained_models` folder of the plugin and try once more.

**"The environment has numpy X but this QGIS build ships numpy Y."**
QGIS was updated to a build with another major version of NumPy, and its GDAL cannot be loaded from the old environment. Click **Prepare environment**: the libraries are reinstalled with the matching version.

**The dependencies dialog appears again after updating the plugin.**
That is expected. Updating replaces the plugin folder, which holds the environment. Prepare it again.

## Starting a run

**"The isolated environment is not ready" or "The ONNX models are missing".**
The run was started from the Processing Toolbox before the environment existed. Click the palm icon in the toolbar and then **Prepare environment**.

**"The input raster has no coordinate reference system."**
Assign the UTM zone of the flight with **Raster > Projections > Assign Projection**, and run again.

**"The input raster is in a geographic CRS (EPSG:4326), in degrees."**
Reproject the orthomosaic to the UTM zone of the flight with **Raster > Projections > Warp (Reproject)**, and run on the result. The plugin does not reproject, because areas and coordinates need metres.

**"The input raster CRS does not use metres."**
The same: reproject to the UTM zone of the flight.

**"The input raster has N band(s); an RGB orthomosaic (3 bands) is needed."**
The raster is a single band or a palette image. Export the orthomosaic as RGB from the photogrammetry software.

**"Choose an output folder."**
Set **Output folder** to a folder you can write to.

**"No window fits in a W x H px raster with a window radius of R px."**
The raster is smaller than one window (512 px with the defaults). Use a larger raster.

## Warnings in the log

A warning does not stop the run.

| Warning | Meaning | What to do |
|---|---|---|
| *Pixel size is X cm, outside the supported 1-5 cm range* | The models were trained on mosaics of about 1 to 5 cm | Finer than 1 cm: resample the orthomosaic to about 4 cm, by averaging. Coarser than 5 cm: resampling does not help; fly lower, at 5 cm/pixel or less |
| *The CRS is projected in metres but is not UTM* | Areas are valid; the `UTM(ESTE)` and `UTM(NORTE)` fields hold coordinates in that CRS | Nothing, if that is the CRS you want |
| *That accumulator needs X GB...* or *Each inference will move a X MB batch...* | The run may need more memory than the computer has | Nothing: if it does not fit, the plugin switches to low-memory mode by itself. You can also tick **Optimise memory use** |
| *N windows: X times as many as the defaults would produce* | The window parameters make the run slower | Go back to the defaults (256 and 192) |
| *Window radius is X px instead of the 256 px the model was trained with* | The model may reject that window size | Go back to 256 |
| *Crown polygons differ from the model count* | A few crowns were merged or dropped when vectorizing. The report uses the polygons | Nothing; the report, the table and the layers agree |

## During or after a run

**QGIS runs out of memory, or the run stops with "The models failed in the isolated environment" and a `MemoryError`.**
Tick **Optimise memory use** in the dialog of the algorithm. The result is the same. Close other programs, or process the orthomosaic in tiles. The plugin checks the memory before it starts and switches to that mode by itself, but it cannot foresee memory that other programs take during the run. The lines *Peak memory after ...* of the log tell at which stage the memory ran out.

**The run stops with "Not enough memory for this orthomosaic" or "Not enough room in the output folder".**
The check before the run found that not even one strip fits in the free memory, or that the output folder has no room for the rasters and the temporary files. Close other programs, free space or choose another output folder, or split the orthomosaic into parts.

**The run stops with "Not enough memory to separate the crowns".**
In low-memory mode the crowns are separated one patch of palms at a time, so the memory follows the largest continuous patch. A continuous stand can be a single patch almost as large as the orthomosaic, and cutting it needs about 120 bytes per pixel of its bounding box. The message gives the size of the patch and the memory it needs. Close other programs, or split the orthomosaic into parts so that the stand is divided.

**The run is slow.**
Time grows with the area. The models run on the CPU, and a GPU is not used. The log shows the number of windows before the models start. Clip the orthomosaic to the area of interest and keep the default window parameters.

**No palms are detected.**
Check, in this order: that the raster is an RGB orthomosaic and not a single band or a DSM; the pixel size (1 to 5 cm); that the area has one of the three species; and that the image is not blurred or very dark. Run the [quick start](quickstart.md) to confirm the installation itself works.

**Few *Euterpe precatoria* or *Oenocarpus bataua* are detected.**
This is a known limit of the models, not an error. See [Accuracy and limitations](limitations.md).

**Neighbouring crowns look joined in `detected_individuals.tif`.**
All the crowns of a species have the same pixel value, so in one colour they look joined; a one-pixel gap separates them. Use `detected_individuals_polygons.shp`.

**A band along the edge of the raster is empty.**
The outer 64 px fall outside every window core. Leave a margin around the area you need.

**The areas of the crowns do not add up to the area in the report.**
They measure different things: see [Reading the areas](usage.md#reading-the-areas).

**The run stops with an error about an invalid geometry.**
Versions before 1.2.0 could write an invalid polygon for a crown whose two parts touched only at a corner. Update the plugin.

## Reporting a problem

Open an issue at [github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues) with:

1. The version of the plugin, of QGIS and of the operating system (**Help > About** in QGIS).
2. The log. In the algorithm dialog, open the **Log** tab and click the **Save Log to File** button; for an installation problem, copy the text of the dependencies dialog.
3. The size, pixel size and CRS of the raster (**Layer Properties > Information**).
