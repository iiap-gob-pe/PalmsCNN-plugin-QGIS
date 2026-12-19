# Troubleshooting

Find the message you see, or the symptom, in the sections below. If the problem is not here, [open an issue](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues) and attach the log (see [Reporting a problem](#reporting-a-problem)).

## Installing the plugin

**The plugin does not appear in the plugin manager.**
It needs QGIS 3.40 or later. Check the version in **Help > About**.

**The plugin is installed but there is no palm icon and nothing in the Processing Toolbox.**
Open **Plugins > Manage and Install Plugins > Installed** and tick the plugin. If it shows an error when loading, open **View > Panels > Log Messages** and read the **Python** tab.

## Installing the environment

**"No se pudo crear el entorno. Revise el registro de arriba."**
Read the last lines of the log in the dependencies dialog. The usual causes:

| What the log shows | Cause | What to do |
|---|---|---|
| Connection, timeout or SSL errors while installing or downloading | No Internet access, or a proxy or firewall blocks `pypi.org` or `github.com` | Connect to an open network and click **Preparar entorno** (*Prepare environment*) again. On an institutional network, ask for those two sites to be allowed |
| `Permission denied` or `Access is denied` | The plugin folder cannot be written to, or an antivirus blocks the new files | Check that your user can write to the QGIS profile folder; close other QGIS windows; try again |
| `[no se pudo iniciar: ...python.exe]` | The Python of QGIS was not found | Reinstall QGIS with the official installer |
| `No module named ensurepip` (Linux) | Debian and Ubuntu ship that part of Python as a separate package | `sudo apt install python3-venv`, then **Preparar entorno** again |
| `No matching distribution found` | The Python of this QGIS has no prebuilt package for a library | Use one of the [tested QGIS versions](installation.md#requirements) |

After fixing the cause, click **Preparar entorno** again to finish an incomplete environment.

**"Entorno detectado, pero faltan los modelos."**
The download of the models did not finish. Click **Preparar entorno**: only the model step is repeated.

**A model fails verification.**
The downloaded file does not match its published SHA-256, usually because the download was cut. Click **Preparar entorno** again. If it keeps failing, delete the `.onnx` files in the `trained_models` folder of the plugin and try once more.

**"El entorno tiene numpy X pero esta versión de QGIS trae numpy Y."**
QGIS was updated to a build with another major version of NumPy, and its GDAL cannot be loaded from the old environment. Click **Preparar entorno**: the libraries are reinstalled with the matching version.

**The dependencies dialog appears again after updating the plugin.**
That is expected. Updating replaces the plugin folder, which holds the environment. Prepare it again.

## Starting a run

**"El entorno aislado no está listo" or "Faltan los modelos ONNX".**
The run was started from the Processing Toolbox before the environment existed. Click the palm icon in the toolbar and then **Preparar entorno**.

**"El ráster de entrada no tiene sistema de referencia de coordenadas."**
Assign the UTM zone of the flight with **Raster > Projections > Assign Projection**, and run again.

**"El ráster de entrada está en un SRC geográfico (EPSG:4326), en grados."**
Reproject the orthomosaic to the UTM zone of the flight with **Raster > Projections > Warp (Reproject)**, and run on the result. The plugin does not reproject, because areas and coordinates need metres.

**"El SRC del ráster de entrada (...) no usa metros."**
The same: reproject to the UTM zone of the flight.

**"El ráster de entrada tiene N banda(s); se necesita un ortomosaico RGB (3 bandas)."**
The raster is a single band or a palette image. Export the orthomosaic as RGB from the photogrammetry software.

**"Elija una carpeta de salida."**
Set **Carpeta de salida** (*Output folder*) to a folder you can write to.

**"Ninguna ventana cabe en un ráster de WxH px con un radio de ventana de R px."**
The raster is smaller than one window (512 px with the defaults). Use a larger raster.

## Warnings in the log

A warning does not stop the run.

| Warning | Meaning | What to do |
|---|---|---|
| *El tamaño de píxel es de X cm, fuera del rango admitido de 1-5 cm* | The models were trained at about 4 cm | Resample the orthomosaic to about 4 cm for reliable results |
| *El SRC (...) está proyectado en metros pero no es UTM* | Areas are valid; the `UTM(ESTE)` and `UTM(NORTE)` fields hold coordinates in that CRS | Nothing, if that is the CRS you want |
| *Ese acumulador necesita X GB...* or *Cada inferencia moverá un lote de X MB...* | The run may need more memory than the computer has | Tick **Optimizar el uso de memoria** (*Optimise memory use*) |
| *N ventanas: X veces las que producirían los valores por defecto* | The window parameters make the run slower | Go back to the defaults (256 and 192) |
| *El radio de ventana es de X px en lugar de los 256 px con los que se entrenó el modelo* | The model may reject that window size | Go back to 256 |
| *Los polígonos de copas (...) difieren del conteo del modelo* | A few crowns were merged or dropped when vectorizing. The report uses the polygons | Nothing; the report, the table and the layers agree |

## During or after a run

**QGIS runs out of memory, or the run stops with "Los modelos fallaron en el entorno aislado" and a `MemoryError`.**
Tick **Optimizar el uso de memoria** in the advanced parameters. The result is the same. Close other programs, or process the orthomosaic in tiles.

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
