# Solución de problemas { #troubleshooting }

Busque el mensaje que ve, o el síntoma, en las secciones siguientes. Si el problema no figura aquí, [abra una incidencia](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/issues) y adjunte el registro (consulte [Reporte de un problema](#reporting-a-problem)).

## Instalación del complemento { #installing-the-plugin }

**El complemento no aparece en el administrador de complementos.**
Requiere QGIS 3.40 o posterior. Verifique la versión en **Help > About**.

**El complemento está instalado, pero no hay ícono de palmera ni nada en la Processing Toolbox.**
Abra **Plugins > Manage and Install Plugins > Installed** y marque el complemento. Si muestra un error al cargarse, abra **View > Panels > Log Messages** y lea la pestaña **Python**.

## Instalación del entorno { #installing-the-environment }

**"No se pudo crear el entorno. Revise el registro de arriba."**
Lea las últimas líneas del registro en el diálogo de dependencias. Las causas habituales:

| Qué muestra el registro | Causa | Qué hacer |
|---|---|---|
| Errores de conexión, de tiempo de espera o de SSL durante la instalación o la descarga | No hay acceso a Internet, o un proxy o cortafuegos bloquea `pypi.org` o `github.com` | Conéctese a una red abierta y haga clic nuevamente en **Preparar entorno**. En una red institucional, solicite que se permitan esos dos sitios |
| `Permission denied` o `Access is denied` | No se puede escribir en la carpeta del complemento, o un antivirus bloquea los archivos nuevos | Verifique que su usuario pueda escribir en la carpeta del perfil de QGIS; cierre las demás ventanas de QGIS; inténtelo de nuevo |
| `[no se pudo iniciar: ...python.exe]` | No se encontró el Python de QGIS | Reinstale QGIS con el instalador oficial |
| `No module named ensurepip` (Linux) | Debian y Ubuntu distribuyen esa parte de Python como un paquete aparte | `sudo apt install python3-venv` y luego **Preparar entorno** nuevamente |
| `No matching distribution found` | El Python de este QGIS no tiene un paquete precompilado para alguna biblioteca | Use una de las [versiones de QGIS probadas](installation.md#requirements) |

Después de corregir la causa, haga clic nuevamente en **Preparar entorno** para terminar un entorno incompleto.

**"Entorno detectado, pero faltan los modelos."**
La descarga de los modelos no terminó. Haga clic en **Preparar entorno**: solo se repite el paso de los modelos.

**Un modelo no pasa la verificación.**
El archivo descargado no coincide con su SHA-256 publicado, por lo general porque la descarga se interrumpió. Haga clic nuevamente en **Preparar entorno**. Si sigue fallando, elimine los archivos `.onnx` de la carpeta `trained_models` del complemento e inténtelo una vez más.

**"El entorno tiene numpy X pero esta versión de QGIS trae numpy Y."**
QGIS se actualizó a una compilación con otra versión mayor de NumPy, y su GDAL no puede cargarse desde el entorno anterior. Haga clic en **Preparar entorno**: las bibliotecas se reinstalan con la versión correspondiente.

**El diálogo de dependencias aparece de nuevo después de actualizar el complemento.**
Es lo esperado. La actualización reemplaza la carpeta del complemento, que contiene el entorno. Prepárelo de nuevo.

## Inicio de una ejecución { #starting-a-run }

**"El entorno aislado no está listo" o "Faltan los modelos ONNX".**
La ejecución se inició desde la Processing Toolbox antes de que existiera el entorno. Haga clic en el ícono de palmera de la barra de herramientas y luego en **Preparar entorno**.

**"El ráster de entrada no tiene sistema de referencia de coordenadas."**
Asigne la zona UTM del vuelo con **Raster > Projections > Assign Projection** y ejecute de nuevo.

**"El ráster de entrada está en un SRC geográfico (EPSG:4326), en grados."**
Reproyecte el ortomosaico a la zona UTM del vuelo con **Raster > Projections > Warp (Reproject)** y ejecute sobre el resultado. El complemento no reproyecta, porque las áreas y las coordenadas requieren metros.

**"El SRC del ráster de entrada (...) no usa metros."**
Lo mismo: reproyecte a la zona UTM del vuelo.

**"El ráster de entrada tiene N banda(s); se necesita un ortomosaico RGB (3 bandas)."**
El ráster es de una sola banda o una imagen con paleta. Exporte el ortomosaico como RGB desde el software de fotogrametría.

**"Elija una carpeta de salida."**
Defina en **Carpeta de salida** una carpeta en la que pueda escribir.

**"Ninguna ventana cabe en un ráster de WxH px con un radio de ventana de R px."**
El ráster es más pequeño que una ventana (512 px con los valores predeterminados). Use un ráster más grande.

## Advertencias en el registro { #warnings-in-the-log }

Una advertencia no detiene la ejecución.

| Advertencia | Significado | Qué hacer |
|---|---|---|
| *El tamaño de píxel es de X cm, fuera del rango admitido de 1-5 cm* | Los modelos se entrenaron con mosaicos de unos 1 a 5 cm | Más fino que 1 cm: remuestree el ortomosaico a unos 4 cm, con el promedio. Más grueso que 5 cm: remuestrear no sirve; vuele más bajo, a 5 cm/píxel o menos |
| *El SRC (...) está proyectado en metros pero no es UTM* | Las áreas son válidas; los campos `UTM(ESTE)` y `UTM(NORTE)` contienen coordenadas en ese SRC | Nada, si ese es el SRC que desea |
| *Ese acumulador necesita X GB...* o *Cada inferencia moverá un lote de X MB...* | La ejecución puede necesitar más memoria de la que tiene la computadora | Nada: si no cabe, el complemento pasa por su cuenta al modo de poca memoria. También puede marcar **Optimizar el uso de memoria** |
| *N ventanas: X veces las que producirían los valores por defecto* | Los parámetros de ventana hacen más lenta la ejecución | Vuelva a los valores predeterminados (256 y 192) |
| *El radio de ventana es de X px en lugar de los 256 px con los que se entrenó el modelo* | El modelo puede rechazar ese tamaño de ventana | Vuelva a 256 |
| *Los polígonos de copas (...) difieren del conteo del modelo* | Algunas copas se fusionaron o se descartaron al vectorizar. El reporte usa los polígonos | Nada; el reporte, la tabla y las capas coinciden |

## Durante o después de una ejecución { #during-or-after-a-run }

**QGIS se queda sin memoria, o la ejecución se detiene con "Los modelos fallaron en el entorno aislado" y un `MemoryError`.**
Marque **Optimizar el uso de memoria** en el diálogo del algoritmo. El resultado es el mismo. Cierre otros programas, o procese el ortomosaico por teselas. El complemento comprueba la memoria antes de empezar y pasa a ese modo por su cuenta, pero no puede prever la memoria que otros programas ocupen durante la ejecución. Las líneas *Pico de memoria tras ...* del registro indican en qué etapa se agotó la memoria.

**La ejecución se detiene con "No hay memoria suficiente para este ortomosaico" o "No hay espacio suficiente en la carpeta de salida".**
La comprobación previa encontró que ni una franja cabe en la memoria libre, o que la carpeta de salida no tiene espacio para los ráster y los archivos temporales. Cierre otros programas, libere espacio o elija otra carpeta de salida, o divida el ortomosaico en partes.

**La ejecución se detiene con "No hay memoria suficiente para separar las copas".**
En el modo de poca memoria las copas se separan parche por parche, de modo que la memoria depende del parche continuo de palmeras más grande. Un rodal continuo puede ser un solo parche casi tan grande como el ortomosaico, y separarlo necesita unos 120 bytes por píxel de su recuadro. El mensaje indica el tamaño del parche y la memoria que necesita. Cierre otros programas, o divida el ortomosaico en partes de modo que el rodal quede dividido.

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
