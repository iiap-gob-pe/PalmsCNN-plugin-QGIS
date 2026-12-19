# Solución de problemas { #troubleshooting }

Busque el mensaje que ve, o el síntoma, en las secciones siguientes. Si el problema no figura aquí, [abra una incidencia](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues) y adjunte el registro (consulte [Reporte de un problema](#reporting-a-problem)).

## Instalación del complemento { #installing-the-plugin }

**El complemento no aparece en el administrador de complementos.**
Requiere QGIS 3.40 o posterior. Verifique la versión en **Help > About**.

**El complemento está instalado, pero no hay ícono de palmera ni nada en la Processing Toolbox.**
Abra **Plugins > Manage and Install Plugins > Installed** y marque el complemento. Si muestra un error al cargarse, abra **View > Panels > Log Messages** y lea la pestaña **Python**.

## Instalación del entorno { #installing-the-environment }

**"Could not create the environment. Check the log above."**
Lea las últimas líneas del registro en el diálogo de dependencias. Las causas habituales:

| Qué muestra el registro | Causa | Qué hacer |
|---|---|---|
| Errores de conexión, de tiempo de espera o de SSL durante la instalación o la descarga | No hay acceso a Internet, o un proxy o cortafuegos bloquea `pypi.org` o `github.com` | Conéctese a una red abierta y haga clic nuevamente en **Prepare environment**. En una red institucional, solicite que se permitan esos dos sitios |
| `Permission denied` o `Access is denied` | No se puede escribir en la carpeta del complemento, o un antivirus bloquea los archivos nuevos | Verifique que su usuario pueda escribir en la carpeta del perfil de QGIS; cierre las demás ventanas de QGIS; inténtelo de nuevo |
| `[could not start: ...python.exe]` | No se encontró el Python de QGIS | Reinstale QGIS con el instalador oficial |
| `No module named ensurepip` (Linux) | Debian y Ubuntu distribuyen esa parte de Python como un paquete aparte | `sudo apt install python3-venv` y luego **Prepare environment** nuevamente |
| `No matching distribution found` | El Python de este QGIS no tiene un paquete precompilado para alguna biblioteca | Use una de las [versiones de QGIS probadas](installation.md#requirements) |

Después de corregir la causa, haga clic nuevamente en **Prepare environment** para terminar un entorno incompleto.

**"Environment detected, but the models are missing."**
La descarga de los modelos no terminó. Haga clic en **Prepare environment**: solo se repite el paso de los modelos.

**Un modelo no pasa la verificación.**
El archivo descargado no coincide con su SHA-256 publicado, por lo general porque la descarga se interrumpió. Haga clic nuevamente en **Prepare environment**. Si sigue fallando, elimine los archivos `.onnx` de la carpeta `trained_models` del complemento e inténtelo una vez más.

**"The environment has numpy X but this QGIS build ships numpy Y."**
QGIS se actualizó a una compilación con otra versión mayor de NumPy, y su GDAL no puede cargarse desde el entorno anterior. Haga clic en **Prepare environment**: las bibliotecas se reinstalan con la versión correspondiente.

**El diálogo de dependencias aparece de nuevo después de actualizar el complemento.**
Es lo esperado. La actualización reemplaza la carpeta del complemento, que contiene el entorno. Prepárelo de nuevo.

## Inicio de una ejecución { #starting-a-run }

**"The isolated environment is not ready" o "The ONNX models are missing".**
La ejecución se inició desde la Processing Toolbox antes de que existiera el entorno. Haga clic en el ícono de palmera de la barra de herramientas y luego en **Prepare environment**.

**"The input raster has no coordinate reference system."**
Asigne la zona UTM del vuelo con **Raster > Projections > Assign Projection** y ejecute de nuevo.

**"The input raster is in a geographic CRS (EPSG:4326), in degrees."**
Reproyecte el ortomosaico a la zona UTM del vuelo con **Raster > Projections > Warp (Reproject)** y ejecute sobre el resultado. El complemento no reproyecta, porque las áreas y las coordenadas requieren metros.

**"The input raster CRS does not use metres."**
Lo mismo: reproyecte a la zona UTM del vuelo.

**"The input raster has N band(s); an RGB orthomosaic (3 bands) is needed."**
El ráster es de una sola banda o una imagen con paleta. Exporte el ortomosaico como RGB desde el software de fotogrametría.

**"Choose an output folder."**
Defina en **Output folder** una carpeta en la que pueda escribir.

**"No window fits in a W x H px raster with a window radius of R px."**
El ráster es más pequeño que una ventana (512 px con los valores predeterminados). Use un ráster más grande.

## Advertencias en el registro { #warnings-in-the-log }

Una advertencia no detiene la ejecución.

| Advertencia | Significado | Qué hacer |
|---|---|---|
| *Pixel size is X cm, outside the supported 1-5 cm range* | Los modelos se entrenaron a unos 4 cm | Remuestree el ortomosaico a unos 4 cm para obtener resultados confiables |
| *The CRS is projected in metres but is not UTM* | Las áreas son válidas; los campos `UTM(ESTE)` y `UTM(NORTE)` contienen coordenadas en ese SRC | Nada, si ese es el SRC que desea |
| *That accumulator needs X GB...* o *Each inference will move a X MB batch...* | La ejecución puede necesitar más memoria de la que tiene la computadora | Marque **Optimise memory use** |
| *N windows: X times as many as the defaults would produce* | Los parámetros de ventana hacen más lenta la ejecución | Vuelva a los valores predeterminados (256 y 192) |
| *Window radius is X px instead of the 256 px the model was trained with* | El modelo puede rechazar ese tamaño de ventana | Vuelva a 256 |
| *Crown polygons differ from the model count* | Algunas copas se fusionaron o se descartaron al vectorizar. El reporte usa los polígonos | Nada; el reporte, la tabla y las capas coinciden |

## Durante o después de una ejecución { #during-or-after-a-run }

**QGIS se queda sin memoria, o la ejecución se detiene con "The models failed in the isolated environment" y un `MemoryError`.**
Marque **Optimise memory use** en los parámetros avanzados. El resultado es el mismo. Cierre otros programas, o procese el ortomosaico por teselas.

**La ejecución es lenta.**
El tiempo aumenta con el área. Los modelos se ejecutan en la CPU y no se usa una GPU. El registro muestra el número de ventanas antes de que los modelos comiencen. Recorte el ortomosaico al área de interés y mantenga los parámetros de ventana predeterminados.

**No se detectan palmeras.**
Verifique, en este orden: que el ráster sea un ortomosaico RGB y no una sola banda ni un DSM; el tamaño de píxel (1 a 5 cm); que el área tenga alguna de las tres especies; y que la imagen no esté borrosa ni muy oscura. Ejecute el [inicio rápido](quickstart.md) para confirmar que la instalación en sí funciona.

**Se detectan pocas *Euterpe precatoria* u *Oenocarpus bataua*.**
Es una limitación conocida de los modelos, no un error. Consulte [Exactitud y limitaciones](limitations.md).

**Las copas vecinas se ven unidas en `detected_individuals.tif`.**
Todas las copas de una especie tienen el mismo valor de píxel, por lo que en un solo color se ven unidas; las separa un espacio de un píxel. Use `detected_individuals_polygons.shp`.

**Una franja a lo largo del borde del ráster está vacía.**
Los 64 px exteriores quedan fuera del núcleo de todas las ventanas. Deje un margen alrededor del área que necesita.

**Las áreas de las copas no suman el área del reporte.**
Miden cosas distintas: consulte [Lectura de las áreas](usage.md#reading-the-areas).

**La ejecución se detiene con un error sobre una geometría no válida.**
Las versiones anteriores a la 1.2.0 podían escribir un polígono no válido para una copa cuyas dos partes se tocaban solo en una esquina. Actualice el complemento.

## Reporte de un problema { #reporting-a-problem }

Abra una incidencia en [github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues) con:

1. La versión del complemento, de QGIS y del sistema operativo (**Help > About** en QGIS).
2. El registro. En el diálogo del algoritmo, abra la pestaña **Log** y haga clic en el botón **Save Log to File**; si se trata de un problema de instalación, copie el texto del diálogo de dependencias.
3. El tamaño, el tamaño de píxel y el SRC del ráster (**Layer Properties > Information**).
