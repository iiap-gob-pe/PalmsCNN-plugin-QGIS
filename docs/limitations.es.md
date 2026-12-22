# Exactitud y limitaciones { #accuracy-and-limitations }

## Validación { #validation }

La versión 1.2.0 se validó con puntos sobre tres ortomosaicos, en Madre de Dios, Loreto y Ucayali, con unos 1 900 puntos por sitio:

| Especie | Precisión | Exhaustividad (recall) |
|---|---|---|
| *Mauritia flexuosa* | 0.95–1.00 | 0.65–0.89 |
| *Oenocarpus bataua* | 0.82–1.00 | 0.48–0.63 |
| *Euterpe precatoria* | 0.83–1.00 | 0.11–0.21 |

La precisión es la proporción de lo que el complemento marca como una especie que realmente corresponde a esa especie. La exhaustividad (recall) es la proporción de esa especie que el complemento encuentra.

## Qué significa esto para sus resultados { #what-this-means-for-your-results }

- ***Mauritia flexuosa*:** apta para conteos operativos.
- ***Oenocarpus bataua*:** lo que se detecta es casi siempre correcto, pero se omite aproximadamente la mitad de las copas.
- ***Euterpe precatoria*:** se omite la mayoría de las copas.

Considere los conteos de *O. bataua* y *E. precatoria* como **valores mínimos** y calíbrelos con datos de campo antes de usarlos en un inventario.

## Otras limitaciones { #other-limits }

- **Resolución.** Los modelos se entrenaron a unos 4 cm/píxel y el posprocesamiento se ajustó a unos 4.5 cm. Los resultados a otras resoluciones dentro del rango admitido de 1 a 5 cm están menos probados. Fuera de ese rango la ejecución emite una advertencia: cabe esperar copas omitidas o fusionadas; remuestree el ortomosaico a unos 4 cm.
- **Área de la copa.** Una copa se escribe con el tamaño que le asigna el modelo, que es menor que la huella completa de su dosel. Para la cobertura, use las hectáreas del reporte, que provienen de la capa de cobertura. Consulte [Lectura de las áreas](usage.md#reading-the-areas).
- **Bordes.** Los 64 px exteriores del ráster quedan vacíos, y una copa cortada por el borde se conserva solo con su parte visible. Deje un margen alrededor del área que necesita.
- **Imágenes.** El complemento se validó con ortomosaicos de la Amazonía peruana. Otras regiones, y especies de palmeras distintas de estas tres, no han sido probadas.
- **Versiones.** Las versiones 1.0.1 a 1.1.0 preprocesaban las imágenes de forma distinta a la versión validada y detectaban menos *O. bataua* y *E. precatoria*. Use la versión 1.2.0 o una posterior.
- **Plataformas.** Probado en Windows, en Linux (Ubuntu 24.04, en un contenedor sin pantalla) y en macOS 26.6 (Apple Silicon, QGIS 3.44.16). Las Mac con procesador Intel no han sido probadas.
