# Ejemplos { #examples }

La carpeta [`example/`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/tree/main/example) del repositorio contiene tres recortes pequeños de los ortomosaicos usados para validar el complemento, uno por región, con todos los archivos que el complemento escribe para cada uno. Úselos para probar el complemento sin imágenes propias y para ver cómo es cada salida antes de procesar un vuelo completo.

| Sitio | Carpeta | Tamaño | Píxel | SRC | *M. flexuosa* | *E. precatoria* | *O. bataua* |
|---|---|---|---|---|---|---|---|
| [Loreto](#loreto) | `example/loreto` | 1536 x 1536 px (51 m) | 3.35 cm | EPSG:32718 | 22 | 2 | 6 |
| [Madre de Dios](#madre-de-dios) | `example/madre_de_dios` | 1536 x 1536 px (41 m) | 2.67 cm | EPSG:32719 | 12 | 3 | 3 |
| [Ucayali](#ucayali) | `example/ucayali` | 1536 x 1536 px (50 m) | 3.22 cm | EPSG:32718 | 4 | 2 | 5 |

Los conteos corresponden a las copas que el complemento (versión 1.2.0) detecta en cada recorte, tal como figuran en su `detected_individuals_report.csv`.

En las figuras, el naranja es *Mauritia flexuosa*, el cian *Euterpe precatoria* y el magenta *Oenocarpus bataua*.

## Configuración { #configuration }

Los tres ejemplos se ejecutaron de la misma manera:

| Parámetro | Valor |
|---|---|
| Ráster de entrada | `orthomosaic.tif` de la carpeta |
| Radio de ventana | 256 (valor predeterminado) |
| Radio interno de ventana | 192 (valor predeterminado) |
| Optimizar el uso de memoria | desactivado (valor predeterminado) |
| Carpeta de salida | una carpeta vacía |

## Loreto { #loreto }

Un rodal denso de *Mauritia flexuosa* con algunos *Oenocarpus bataua*. Las copas que se tocan se separan una por una.

**Entrada**

![Ortomosaico de Loreto](images/examples/loreto_input.jpg){ width="420" }

**Resultados**

| Salida | | Contenido |
|---|---|---|
| `detected_coverage.tif` | ![Cobertura](images/examples/loreto_coverage.jpg){ width="300" } | Cobertura por especie |
| `detected_individuals.tif` | ![Copas](images/examples/loreto_individuals.jpg){ width="300" } | Copas individuales |
| `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` | ![Polígonos](images/examples/loreto_polygons.jpg){ width="300" } | Un polígono y un punto por copa |

| Especie | Copas | Cobertura (ha) |
|---|---|---|
| *Mauritia flexuosa* | 22 | 0.0908 |
| *Euterpe precatoria* | 2 | 0.0017 |
| *Oenocarpus bataua* | 6 | 0.0100 |
| Total | 30 | 0.1025 |

## Madre de Dios { #madre-de-dios }

Un grupo de *Mauritia flexuosa* rodeado por las otras dos especies, con un tamaño de píxel más fino (2.67 cm).

**Entrada**

![Ortomosaico de Madre de Dios](images/examples/madre_de_dios_input.jpg){ width="420" }

**Resultados**

| Salida | | Contenido |
|---|---|---|
| `detected_coverage.tif` | ![Cobertura](images/examples/madre_de_dios_coverage.jpg){ width="300" } | Cobertura por especie |
| `detected_individuals.tif` | ![Copas](images/examples/madre_de_dios_individuals.jpg){ width="300" } | Copas individuales |
| `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` | ![Polígonos](images/examples/madre_de_dios_polygons.jpg){ width="300" } | Un polígono y un punto por copa |

| Especie | Copas | Cobertura (ha) |
|---|---|---|
| *Mauritia flexuosa* | 12 | 0.0385 |
| *Euterpe precatoria* | 3 | 0.0016 |
| *Oenocarpus bataua* | 3 | 0.0049 |
| Total | 18 | 0.0450 |

## Ucayali { #ucayali }

Palmeras dispersas de las tres especies entre árboles latifoliados.

**Entrada**

![Ortomosaico de Ucayali](images/examples/ucayali_input.jpg){ width="420" }

**Resultados**

| Salida | | Contenido |
|---|---|---|
| `detected_coverage.tif` | ![Cobertura](images/examples/ucayali_coverage.jpg){ width="300" } | Cobertura por especie |
| `detected_individuals.tif` | ![Copas](images/examples/ucayali_individuals.jpg){ width="300" } | Copas individuales |
| `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` | ![Polígonos](images/examples/ucayali_polygons.jpg){ width="300" } | Un polígono y un punto por copa |

| Especie | Copas | Cobertura (ha) |
|---|---|---|
| *Mauritia flexuosa* | 4 | 0.0182 |
| *Euterpe precatoria* | 2 | 0.0009 |
| *Oenocarpus bataua* | 5 | 0.0081 |
| Total | 11 | 0.0271 |

## Notas sobre los archivos de muestra { #notes-on-the-sample-files }

- Los recortes se almacenan como GeoTIFF con compresión JPEG para mantener pequeño el repositorio, y las salidas de las carpetas se generaron a partir de estos mismos archivos. Otra compilación de GDAL puede decodificar un JPEG con pequeñas diferencias, por lo que una copa en el límite de detección puede diferir.
- Los dos ráster de salida de las carpetas se recomprimieron con DEFLATE; el complemento los escribe sin compresión. Los valores son los mismos.
- Los 64 px exteriores de un ráster quedan vacíos, lo que se nota en recortes tan pequeños como estos.
