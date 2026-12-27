# Exactitud y limitaciones { #accuracy-and-limitations }

## Validación { #validation }

El complemento se evaluó en tres ortomosaicos de unas 1,8 ha, en Madre de Dios y Loreto (aguajal) y Ucayali (tierra firme), ninguno usado para entrenar los modelos, frente a copas de palmeras delineadas a mano. Estos son los resultados del artículo (Tablas 3 y 4), obtenidos con la versión 1.2.0. La versión 1.2.1 solo cambia textos y da las mismas salidas.

### Detección y especie: capa de cobertura, por puntos { #detection-and-species-cover-layer-by-points }

Puntos de la muestra enriquecida de cada ortomosaico (975, 909 y 790), sorteados por clase de la malla de validación de 3 m después de mover puntos a mano sobre las copas de las palmeras menos frecuentes, comparados con la capa de cobertura `detected_coverage.tif`:

| Especie | Precisión | Exhaustividad (recall) |
|---|---|---|
| *Mauritia flexuosa* | 0.98–1.00 | 0.78–0.89 |
| *Oenocarpus bataua* | 0.91–0.96 | 0.42–0.61 |
| *Euterpe precatoria* | 0.75–1.00 | 0.06–0.24 |

La precisión es la proporción de lo que el complemento marca como una especie que realmente corresponde a esa especie. La exhaustividad (recall) es la proporción de esa especie que el complemento encuentra.

### Conteo y contorno de copas: capa de copas, copa por copa { #counting-and-crown-outlines-crown-layer-crown-by-crown }

Cada copa predicha (`detected_individuals_polygons.shp`) se emparejó con a lo sumo una copa dibujada a mano. Una pareja cuenta cuando el centroide de la predicción cae dentro de la copa de referencia y al menos la mitad de la predicción se superpone con ella.

| Especie | Precisión | Exhaustividad (recall) | F1 |
|---|---|---|---|
| *Mauritia flexuosa* | 0.80–0.95 | 0.90–0.95 | 0.87–0.95 |
| *Oenocarpus bataua* | 0.29–0.92 | 0.57–0.80 | 0.42–0.81 |
| *Euterpe precatoria* | 0.97–1.00 | 0.17–0.50 | 0.30–0.67 |

- **Los contornos de copa son pequeños a propósito.** El IoU medio de las copas emparejadas fue de 0.52–0.60. Una copa predicha queda en un 93–97 % dentro de su copa de referencia, pero solo cubre el 53–64 % de ella. Antes de separar las copas que se tocan, el posprocesamiento las adelgaza para que las vecinas se separen y se cuenten, y después no las vuelve a hacer crecer.
- **Por eso el área de copa se subestima.** El `ÁREA(m2)` de una copa fue en promedio de 6.6 a 9.1 m² menor que la copa de referencia (29–39 %), con un RMSE de 8.2–10.5 m².
- **La cobertura total se lee de la capa de cobertura.** Sobre todo el ortomosaico, la capa de cobertura quedó entre −20 % y +5 % del área total de las copas de referencia (−6 % a +9 % para *M. flexuosa*). La suma de los polígonos de copa quedó un 22–46 % por debajo. Para el área que cubre una especie, use las hectáreas del reporte, que provienen de la capa de cobertura, y lea el área de cada copa como una subestimación, o corríjala con datos de campo.

## Qué significa esto para sus resultados { #what-this-means-for-your-results }

- ***Mauritia flexuosa*:** apta para conteos operativos.
- ***Oenocarpus bataua*:** lo que se detecta es casi siempre correcto, pero se omite aproximadamente la mitad de las copas.
- ***Euterpe precatoria*:** se omite la mayoría de las copas.

Considere los conteos de *O. bataua* y *E. precatoria* como **valores mínimos** y calíbrelos con datos de campo antes de usarlos en un inventario.

## Otras limitaciones { #other-limits }

- **Resolución.** Los modelos se entrenaron con mosaicos volados a 60-150 m, de unos 1 a 5 cm/píxel, con aumento de datos por zoom (0,8 a 1,2) para simular otras alturas de vuelo (Tagle Casapia et al., 2025), y el posprocesamiento se ajustó a unos 4.5 cm. Los resultados a otras resoluciones dentro del rango admitido de 1 a 5 cm están menos probados. Fuera de ese rango la ejecución emite una advertencia: cabe esperar copas omitidas o fusionadas. Un ortomosaico más fino se puede remuestrear a unos 4 cm, con el promedio; uno más grueso no se arregla remuestreando, porque un píxel más fino no recupera el detalle, y necesita un vuelo más bajo.
- **Área de la copa.** Una copa se escribe con el tamaño que le asigna el modelo, que es menor que la huella completa de su dosel. Para la cobertura, use las hectáreas del reporte, que provienen de la capa de cobertura. Consulte [Lectura de las áreas](usage.md#reading-the-areas).
- **Bordes.** Los 64 px exteriores del ráster quedan vacíos, y una copa cortada por el borde se conserva solo con su parte visible. Deje un margen alrededor del área que necesita.
- **Imágenes.** El complemento se validó con ortomosaicos de la Amazonía peruana. Otras regiones, y especies de palmeras distintas de estas tres, no han sido probadas.
- **Versiones.** Las versiones 1.0.1 a 1.1.0 preprocesaban las imágenes de forma distinta a la versión validada y detectaban menos *O. bataua* y *E. precatoria*. Use la versión 1.2.0 o una posterior.
- **Plataformas.** Probado en Windows, en Linux (Ubuntu 24.04, en un contenedor sin pantalla) y en macOS 26.6 (Apple Silicon, QGIS 3.44.16). Las Mac con procesador Intel no han sido probadas.
